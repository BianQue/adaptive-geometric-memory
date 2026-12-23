import argparse
import csv
import hashlib
import itertools
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from memory import cells, tile_reader
from scenes import oracle
from workload import (
    GRID,
    LIMIT,
    Intervals,
    fit,
    pack,
    pool,
    quantiles,
    query,
    trace,
    uniform,
    workload,
)
from workload_data import DYNAMIC, EXTERNAL, load


def write(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def greedy(w, grid, bins):
    a, b = np.searchsorted(grid, [w.left, w.right], side="right")
    cuts = [0, LIMIT]
    for _ in range(bins - 1):
        scores = (
            np.bincount(a, minlength=len(grid)) - np.bincount(b, minlength=len(grid))
        ).cumsum()
        scores[np.searchsorted(grid, cuts)] = -1
        i = scores.argmax()
        cuts.append(grid[i])
        keep = (a > i) | (b <= i)
        a, b = a[keep], b[keep]
    return np.array(sorted(cuts), dtype=np.uint16)


def grid_for(z):
    m = cells(z, 8, 8).min(-1)
    return np.unique(
        np.r_[GRID[::2], quantiles(z, 256), quantiles(m, 16), quantiles(m, 64), LIMIT]
    )


def design(z, old, key, law="track"):
    samples = [workload(old, f"{key}/design{i}", law=law) for i in range(4)]
    return samples, [trace(z, q) for q in samples]


def profiles(z, old, key, prior, fixed):
    grid = grid_for(z)
    m = cells(z, 8, 8).min(-1)
    samples, traces = design(z, old, key)
    pilot = pool(traces)
    reaches = np.array([q.reach for q in itertools.chain(*samples)])
    y, x = np.array([(q.y, q.x) for q in itertools.chain(*samples)]).T
    minima = m[y // 16, x // 16, (y % 16 // 8) * 2 + x % 16 // 8].astype(int)
    proxy = Intervals(
        np.arange(len(y)),
        np.minimum(minima, reaches),
        np.maximum(minima, reaches + (minima <= reaches)),
        len(y),
    )
    learned = fit(pilot, 16, grid)
    result = {
        "mean": learned,
        "tail": fit(pilot.tail(1), 16, grid),
        "cell": quantiles(m, 16),
        "pixel": quantiles(z, 16),
        "reach": quantiles(reaches, 16),
        "fixed": fixed,
        "history": prior,
        "short": fit(traces[0], 16, grid),
        "greedy": greedy(pilot, grid, 16),
        "proxy": fit(proxy, 16, grid),
        "risk": learned,
        "log": np.r_[0, 1, np.geomspace(400, 6000, 14), LIMIT].astype(np.uint16),
        "range": uniform(400, 4000, 16),
        "previous": quantiles(old, 16),
        "wide": fit(pilot, 64, grid),
        "coarse": quantiles(m, 64),
        "cell64": quantiles(m, 64),
    }
    result["wrong"] = fit(pool(design(z, old, key, "shift")[1]), 16, grid)
    result["planes"] = fit(pool(design(z, old, key, "planes")[1]), 16, grid)
    assert pilot.reads(learned).sum() <= min(
        pilot.reads(result[n]).sum() for n in ["cell", "greedy", "short", "proxy"]
    )
    return result, grid, pilot


def scene_run(scene):
    domain = "Bonn" if scene in DYNAMIC else "UW"
    frames = list(load(scene))
    ids = [
        {
            "domain": domain,
            "scene": scene,
            "i": i,
            "path": name,
            "sha256": sha,
            "raster": hashlib.sha256(z.tobytes()).hexdigest(),
        }
        for i, (name, sha, z) in enumerate(frames)
    ]
    assert len(frames) == 32
    data = [z for _, _, z in frames]
    cal = pool(
        [
            trace(data[i * 2 + 1], workload(data[i * 2], f"{scene}/{i}/history"))
            for i in range(4)
        ]
    )
    prior = fit(cal, 16)
    fixed = min(
        [
            uniform(l, h, 16)
            for l in [1, 400, 800, 1200]
            for h in [1800, 2600, 4000, 6000, 8000]
        ],
        key=lambda e: cal.reads(e).sum(),
    )
    rows = []
    for i in range(4, 16):
        old, z = data[2 * i : 2 * i + 2]
        key = f"{scene}/{i}"
        models, grid, pilot = profiles(z, old, key, prior, fixed)
        for law in ["track", "shift", "planes"]:
            audit = workload(old, key + "/audit", law=law)
            truth = np.array([oracle(z, q) <= q.reach for q in audit])
            w = trace(z, audit)
            test_opt = fit(w, 16, grid)
            opts = {**models, "oracle": test_opt}
            for label, e in opts.items():
                bits = 4 if label == "coarse" else 6
                packed = pack(z, e, bits)
                reads, stops, visits = query(
                    packed, e, audit, tile_reader(z), label == "risk", bits
                )
                assert np.array_equal(stops, truth), (scene, i, label)
                if label not in ("risk", "coarse"):
                    assert np.array_equal(w.reads(e), reads)
                    assert np.array_equal(w.tail(1).reads(e), reads > 1)
                if label == "mean":
                    assert reads.sum() >= w.reads(test_opt).sum()
                rows.append(
                    {
                        "domain": domain,
                        "scene": scene,
                        "pair": i,
                        "law": law,
                        "model": label,
                        "n": w.size,
                        "stops": stops.sum(),
                        "reads": reads.sum(),
                        "over1": (reads > 1).sum(),
                        "zero": (reads == 0).sum(),
                        "errors": (stops != truth).sum(),
                        "visits": visits,
                        "bytes": packed.nbytes + e.nbytes,
                        "pilot": pilot.reads(e).sum()
                        if label not in ("risk", "coarse")
                        else "",
                        "edges": " ".join(map(str, e))
                        if law == "track" or label == "oracle"
                        else "",
                    }
                )
    print("tested", scene, flush=True)
    return ids, rows


def summary(rows):
    results = []
    for domain, scenes in [("Bonn", DYNAMIC), ("UW", EXTERNAL)]:
        for law in ["track", "shift", "planes"]:
            group = [r for r in rows if r["domain"] == domain and r["law"] == law]
            for endpoint, reference in [("reads", "cell"), ("over1", "mean")]:

                def vector(model, group=group, scenes=scenes, endpoint=endpoint):
                    return np.array(
                        [
                            sum(
                                int(r[endpoint])
                                for r in group
                                if r["scene"] == s and r["model"] == model
                            )
                            for s in scenes
                        ]
                    )

                base = vector(reference)
                picks = np.random.default_rng(4578539).integers(
                    len(scenes), size=(10000, len(scenes))
                )
                for model in sorted({r["model"] for r in group}):
                    v = vector(model)
                    diff = v - base
                    lo, hi = np.quantile(diff[picks].mean(1) / 6144, [0.025, 0.975])
                    a, b = (diff < 0).sum(), (diff > 0).sum()
                    pval = min(
                        1,
                        2
                        * sum(
                            math.comb(int(a + b), j) for j in range(int(min(a, b)) + 1)
                        )
                        / 2 ** int(a + b),
                    )
                    results.append(
                        {
                            "domain": domain,
                            "law": law,
                            "endpoint": endpoint,
                            "model": model,
                            "events": v.sum(),
                            "n": len(scenes) * 6144,
                            "reference": reference,
                            "reference_events": base.sum(),
                            "delta": diff.mean() / 6144,
                            "lo": lo,
                            "hi": hi,
                            "won": a,
                            "lost": b,
                            "sign_p": pval,
                        }
                    )
    return results


def run(out, jobs):
    out.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(jobs) as pool_:
        data = list(pool_.map(scene_run, DYNAMIC + EXTERNAL))
    ids, rows = ([r for block in chunks for r in block] for chunks in zip(*data))
    write(out / "frames.csv", ids)
    write(out / "audit.csv", rows)
    write(out / "summary.csv", summary(rows))
    print(
        len(rows),
        sum(r["n"] for r in rows),
        sum(r["errors"] for r in rows),
        len({r["raster"] for r in ids}),
    )
    if out.resolve() != Path("workload_results").resolve():
        for path in ["frames.csv", "audit.csv", "summary.csv"]:
            assert (out / path).read_bytes() == (
                Path("workload_results") / path
            ).read_bytes(), path
        print("Three regenerated tables match byte for byte")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("rerun/workload"))
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    run(args.out, args.jobs)
