import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

import numpy as np

from memory import cells, tile_reader
from scenes import Query, oracle, seed
from workload import LIMIT, fit, pack, pool, quantiles, query, trace, uniform
from workload_data import REPEAT, load
from workload_run import grid_for, write


def draw(previous, key, mode, role):
    rng = np.random.default_rng(seed(f"cut-v2:{key}/{mode}/{role}"))
    result = []
    for r in (5, 11, 23, 47):
        if mode == "change":
            y, x = np.nonzero(previous[r:-r, r:-r] >= 2)
            ids = rng.integers(len(x), size=128)
            y, x = y[ids] + r, x[ids] + r
            t = previous[y, x].astype(int) - 1
        else:
            y, x = (rng.integers(r, s - r, 128) for s in previous.shape)
            t = rng.integers(2, 10, 128) * 300
        result.extend(Query(int(i), int(j), r, int(k)) for i, j, k in zip(y, x, t))
    return result


def layout(z, old, key, mode):
    qs = [draw(old, key, mode, i) for i in range(4)]
    m = cells(z, 8, 8).min(-1)
    grid = grid_for(z)
    arms = {f"cell{d}": (10 - d, quantiles(m, 2**d)) for d in (4, 6, 8)}
    arms["uniform10"] = (0, uniform(400, 6000, 1024))
    arms["near10"] = (0, np.r_[np.arange(1024), LIMIT].astype(np.uint16))
    arms["support"] = (
        6,
        np.r_[
            0, 1, 100, 200, 300, 400, 500, 600, np.arange(600, 2701, 300) + 1, LIMIT
        ].astype(np.uint16),
    )
    valid = {}
    for bits in (6, 4, 2, 0):
        if bits >= 4:
            training = pool([trace(z, q, bits) for q in qs[:2]])
            arms[f"fit{10 - bits}"] = (bits, fit(training, 2 ** (10 - bits), grid))
        valid[bits] = pool([trace(z, q, bits) for q in qs[2:]])
    scores = {name: valid[b].reads(e).sum() for name, (b, e) in arms.items()}
    return arms, scores, min(scores, key=scores.get)


def encode(z, bits, e):
    tiles = pack(z, e, bits)
    if bits == 0:
        mode = 0 if e[2] == 400 else 1
        buf = b""
    else:
        mode = bits
        buf = e.astype("<u2").tobytes()
    payload = bytes([mode]) + buf.ljust(514, b"\0") + tiles.tobytes()
    assert len(payload) == 6515
    return payload


def decode(payload):
    mode = payload[0]
    if mode in (0, 1):
        b = 0
        e = (
            uniform(400, 6000, 1024)
            if mode == 0
            else np.r_[np.arange(1024), LIMIT].astype(np.uint16)
        )
    else:
        b = mode
        e = np.frombuffer(payload, "<u2", 1 + (1 << (10 - b)), offset=1)
    return b, e, np.frombuffer(payload, np.uint8, offset=515).reshape(30, 40, 5)


def test_scene(scene):
    frames = list(load(scene))
    rows = []
    ids = [
        {
            "scene": scene,
            "path": n,
            "sha256": h,
            "raster": sha256(z.tobytes()).hexdigest(),
        }
        for n, h, z in frames
    ]
    for i in range(16):
        key = f"{scene}/{i}"
        old, z = [f[-1] for f in frames[2 * i : 2 * i + 2]]
        for mode in ["change", "planes"]:
            arms, scores, choice = layout(z, old, key, mode)
            if mode == "change":
                stale = arms[choice]
            else:
                arms["stale"] = stale
            audit = draw(old, key, mode, "audit")
            truth = [oracle(z, q) <= q.reach for q in audit]
            traces = {bits: trace(z, audit, bits) for bits in (0, 2, 4, 6)}
            ideal = traces[6].reads(np.arange(LIMIT + 1))
            for name, (b, e) in arms.items():
                payload = encode(z, b, e)
                bits, edges, packed = decode(payload)
                assert b == bits and np.array_equal(edges, e)
                c, stops, _visits = query(packed, edges, audit, tile_reader(z), bits=b)
                assert np.array_equal(stops, truth) and np.array_equal(
                    c, traces[b].reads(e)
                )
                assert np.all(c >= ideal)
                if name == "support" and mode == "planes":
                    assert np.array_equal(c, ideal)
                rows.append(
                    {
                        "scene": scene,
                        "family": scene.rstrip("23"),
                        "pair": i,
                        "task": mode,
                        "arm": name,
                        "bits": b,
                        "validation": scores.get(name, ""),
                        "selected": int(name == choice),
                        "n": len(c),
                        "reads": c.sum(),
                        "over1": (c > 1).sum(),
                        "stops": sum(truth),
                        "ideal": ideal.sum(),
                        "errors": (stops != truth).sum(),
                        "bytes": len(payload),
                        "digest": sha256(payload).hexdigest(),
                    }
                )
    print("tested", scene, flush=True)
    return ids, rows


def stats(data):
    result = []
    for name in ["change", "planes"]:
        group = [r for r in data if r["task"] == name]
        families = sorted({r["family"] for r in group})
        assert len(families) == 10

        def vec(arm, group=group, families=families):
            sub = [
                r
                for r in group
                if (r["selected"] if arm in ["selector", "ideal"] else r["arm"] == arm)
            ]
            assert len(sub) == 192
            col = "ideal" if arm == "ideal" else "reads"
            return np.array(
                [
                    np.mean([r[col] for r in sub if r["family"] == g]) / 512
                    for g in families
                ]
            ), sum(r[col] for r in sub)

        baseline, _ = vec("cell6")
        chosen, _ = vec("selector")
        draws = np.random.default_rng(4578539).integers(10, size=(10000, 10))
        for arm in sorted({r["arm"] for r in group} | {"selector", "ideal"}):
            v, total = vec(arm)
            for label, ref in [("cell6", baseline), ("selector", chosen)]:
                delta = v - ref
                lo, hi = np.quantile(delta[draws].mean(1), [0.025, 0.975])
                result.append(
                    {
                        "task": name,
                        "arm": arm,
                        "unweighted_total": total,
                        "weighted": v.mean(),
                        "reference": label,
                        "relative": 1 - v.mean() / ref.mean(),
                        "delta": delta.mean(),
                        "lo": lo,
                        "hi": hi,
                        "wins": sum(delta < 0),
                        "losses": sum(delta > 0),
                    }
                )
    return result


def run(out, jobs):
    out.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(jobs) as executor:
        data = list(executor.map(test_scene, REPEAT))
    ids, rows = ([r for chunk in chunks for r in chunk] for chunks in zip(*data))
    with Path("workload_results/frames.csv").open() as f:
        earlier = {r["raster"] for r in csv.DictReader(f)}
    now = {r["raster"] for r in ids}
    assert len(now) == 384 and not earlier & now
    write(out / "repeat.csv", ids)
    write(out / "precision.csv", rows)
    write(out / "contrasts.csv", stats(rows))
    print(len(rows), sum(r["n"] for r in rows), sum(r["errors"] for r in rows))
    if out.resolve() != Path("workload_results").resolve():
        for path in ["repeat.csv", "precision.csv", "contrasts.csv"]:
            assert (out / path).read_bytes() == (
                Path("workload_results") / path
            ).read_bytes(), path
        print("Three precision tables match byte for byte")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("rerun/workload"))
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    run(args.out, args.jobs)
