import argparse
import cProfile
import pstats
from itertools import combinations
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from memory import cells, tile_reader
from precision import decode, draw, encode, layout
from scenes import Query, oracle
from workload import LIMIT, fit, pack, pool, quantiles, query, trace, workload
from workload_data import load
from workload_run import design, grid_for, write


def exhaustive():
    rng = np.random.default_rng(812)
    grid = np.r_[np.arange(8), LIMIT]
    qs = [
        Query(y, x, r, t)
        for y, x, r in [
            (15, 15, 5),
            (16, 16, 8),
            (13, 16, 11),
            (5, 26, 5),
            (8, 8, 0),
            (23, 8, 8),
        ]
        for t in range(1, 8)
    ]
    checked = 0
    for scale in (1, 4, 8):
        z = (
            rng.integers(0, 9, size=(32 // scale, 32 // scale), dtype=np.uint16)
            .repeat(scale, 0)
            .repeat(scale, 1)
        )
        truth = [oracle(z, q) <= q.reach for q in qs]
        for b in (0, 2, 4, 6):
            w = trace(z, qs, b)
            for k in range(1, 9):
                best = np.full(4, 10**7)
                for middle in combinations(range(1, 8), k - 1):
                    e = np.array([0, *middle, LIMIT], dtype=np.uint16)
                    c, ans, _ = query(pack(z, e, b), e, qs, tile_reader(z), bits=b)
                    assert np.array_equal(truth, ans) and np.array_equal(c, w.reads(e))
                    losses = [c.sum()]
                    for budget in range(3):
                        assert np.array_equal(c > budget, w.tail(budget).reads(e))
                        losses.append((c > budget).sum())
                    best = np.minimum(best, losses)
                    checked += len(qs)
                for score, target in zip([w, w.tail(0), w.tail(1), w.tail(2)], best):
                    assert score.reads(fit(score, k, grid)).sum() == target
    z = np.full((32, 32), 100, np.uint16)
    z[15, 15] = 5
    z[8, 8] = 4
    z[8, 23] = 1
    q = [Query(15, 15, 5, 6)]
    costs = []
    for cuts in ([0, LIMIT], [0, 3, LIMIT]):
        edges = np.array(cuts, dtype=np.uint16)
        c, b, _ = query(pack(z, edges), edges, q, tile_reader(z), True)
        assert b[0]
        costs.append(int(c[0]))
    assert costs == [1, 2], costs
    print("exhaustive decisions", checked, "risk refinement", costs)


def timing(out):
    rows = []
    for scene, i, law in [
        ("balloon", 4, "track"),
        ("balloon2", 0, "change"),
        ("balloon2", 0, "planes"),
    ]:
        frames = list(load(scene))
        old, z = [x[2] for x in frames[2 * i : 2 * i + 2]]
        key = f"{scene}/{i}"
        audit = (
            workload(old, key + "/audit")
            if law == "track"
            else draw(old, key, law, "audit")
        )
        truth = [oracle(z, q) <= q.reach for q in audit]

        def trial(name, law=law, old=old, z=z, key=key, audit=audit, truth=truth):
            start = perf_counter_ns()
            if law == "track":
                if name == "cell":
                    e = quantiles(cells(z, 8, 8).min(-1), 16)
                else:
                    e = fit(pool(design(z, old, key)[1]), 16, grid_for(z))
                packed = pack(z, e)
                b = 6
            else:
                if name == "selector":
                    arms, _, choice = layout(z, old, key, law)
                    b, e = arms[choice]
                elif name == "support":
                    b, e = (
                        6,
                        np.r_[
                            0,
                            1,
                            100,
                            200,
                            300,
                            400,
                            500,
                            600,
                            np.arange(600, 2701, 300) + 1,
                            LIMIT,
                        ].astype(np.uint16),
                    )
                else:
                    b, e = 4, quantiles(cells(z, 8, 8).min(-1), 64)
                b, e, packed = decode(encode(z, b, e))
            mid = perf_counter_ns()
            c, ans, visits = query(packed, e, audit, tile_reader(z), bits=b)
            stop = perf_counter_ns()
            assert np.array_equal(ans, truth)
            return {
                "law": law,
                "name": name,
                "reads": c.sum(),
                "visits": visits,
                "build_ms": (mid - start) / 1e6,
                "serve_ms": (stop - mid) / 1e6,
                "all_ms": (stop - start) / 1e6,
            }

        names = ["cell", "fit"] if law == "track" else ["cell6", "selector"]
        if law == "planes":
            names.append("support")
        for rep in range(-1, 7):
            for name in names[rep % len(names) :] + names[: rep % len(names)]:
                r = trial(name)
                if rep >= 0:
                    rows.append({"rep": rep, **r})
        for name in names:
            obs = [r for r in rows if r["name"] == name and r["law"] == law]
            assert len({r["reads"] for r in obs}) == 1
            print(
                law,
                name,
                obs[0]["reads"],
                [
                    np.round(
                        np.percentile([r[k] for r in obs], [0, 50, 100]), 3
                    ).tolist()
                    for k in ("build_ms", "serve_ms", "all_ms")
                ],
            )
        stats = cProfile.Profile()
        stats.runcall(trial, names[1])
        pstats.Stats(stats).strip_dirs().sort_stats("cumtime").print_stats(7)
    write(out / "timing.csv", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--timing", action="store_true")
    p.add_argument("--out", type=Path, default=Path("rerun/workload"))
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    exhaustive()
    if args.timing:
        timing(args.out)
