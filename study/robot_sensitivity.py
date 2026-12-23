import csv
import json
from pathlib import Path

import numpy as np

from memory import build, decide, edges, plan, tile_reader
from robot_analysis import SEED, D, interval, metric_depth, write
from scenes import Query, oracle, probes, seed


def shifted(grid, name, floor):
    rng = np.random.default_rng(seed(name + ":near"))
    radii = rng.permutation(np.resize([5, 11, 23, 47], 128))
    sign = rng.permutation(np.resize([-1, 1], 128))
    for i, r in enumerate(radii):
        y, x = (int(rng.integers(r, n - r)) for n in grid.shape)
        t = (int(grid[y, x]) or 2000) * (1 + sign[i] * rng.uniform(floor, 0.12))
        yield Query(y, x, int(r), min(32766, max(1, int(t))))


def audit(grid, name, obj):
    floors = [
        0,
        0.0025,
        0.005,
        0.0075,
        0.01,
        0.0125,
        0.015,
        0.0175,
        0.02,
        0.025,
        0.03,
        0.04,
        0.06,
        0.08,
        0.10,
    ]
    qs = [q for floor in floors for q in shifted(grid, name, floor)]
    assert qs[256:384] == list(probes(grid, name, "near", 128))
    qs.extend(probes(grid, name, "far", 128))
    floors.append(-1)
    truth = np.array([oracle(grid, q) > q.reach for q in qs])
    read = tile_reader(grid)
    totals = {}
    for m in ("zeros", "point10", "point_near"):
        index = build(grid, m)
        assert index.nbytes == grid.size // 32
        actual, cost = zip(
            *(decide(q, w, read) for q, w in zip(qs, plan(qs, index, m)))
        )
        assert np.array_equal(truth, actual)
        totals[m] = np.array(cost).reshape(-1, 128).sum(1)
    return [
        dict(id=name, group=obj, floor=f, **{k: v[i] for k, v in totals.items()})
        for i, f in enumerate(floors)
    ]


def aggregate(out, rows, prefix):
    write(out / (prefix + "offset_trials.csv"), rows)
    summary = []
    for f in sorted(set(r["floor"] for r in rows)):
        s = [r for r in rows if r["floor"] == f]
        g = sorted(set(r["group"] for r in s))
        ks = ["zeros", "point10", "point_near"]
        m = np.array([[sum(t[k] for t in s if t["group"] == b) for k in ks] for b in g])
        diff = m[:, 0] - m[:, 1]
        p = np.random.default_rng(SEED).integers(len(g), size=(10000, len(g)))
        lo, hi = interval(diff[p].mean(1) / (128 * len(s) / len(g)))
        summary.append(
            dict(
                floor=f,
                n=len(s) * 128,
                **dict(zip(ks, m.sum(0))),
                delta=diff.sum(),
                negative=(diff < 0).sum(),
                low=lo,
                high=hi,
            )
        )
    write(out / (prefix + "offset.csv"), summary)
    print((out / (prefix + "offset.csv")).read_text())


def run(out):
    rows = []
    centres = []
    for p in sorted((D / "ur").rglob("trial_results.json")):
        name = p.parent.parent.name
        obj = json.loads(p.read_bytes())["object_id"]
        grid = metric_depth(
            np.load(
                next((p.parent / "estimation_scene").glob("*/depth_m.npy")),
                allow_pickle=False,
            )
        )
        rows.extend(audit(grid, name, obj))
        centres.extend(
            int(grid[q.y, q.x])
            for q in probes(grid, name, "near", 128)
            if grid[q.y, q.x]
        )
    aggregate(out, rows, "")
    bins = edges(10)
    print(
        "valid centres",
        len(centres),
        np.quantile(centres, [0, 0.5, 1]),
        "median bin width",
        np.median(np.diff(bins)[np.searchsorted(bins, centres, side="right") - 1]),
    )
    with (out / "ur.csv").open() as f:
        trials = list(csv.DictReader(f))
    results = []
    groups = sorted(set(t["object"] for t in trials))
    p = np.random.default_rng(SEED).integers(len(groups), size=(10000, len(groups)))
    for mode in ["all", "4D", "6D"]:
        a = np.array(
            [
                [
                    sum(
                        r["failure"] == "0"
                        for r in trials
                        if r["object"] == o
                        and r["method"] == m
                        and (mode == "all" or r["mode"] == mode)
                    )
                    for m in ("ppf", "gmcnet")
                ]
                for o in groups
            ]
        )
        den = 6 if mode == "all" else 3
        diff = (a[:, 0] - a[:, 1]) / den
        lo, hi = interval(diff[p].mean(1))
        results.append(
            dict(
                mode=mode,
                ppf=a[:, 0].sum(),
                gmcnet=a[:, 1].sum(),
                per_arm=den * len(groups),
                diff=diff.mean(),
                low=lo,
                high=hi,
            )
        )
    write(out / "registration.csv", results)
    print(results)


if __name__ == "__main__":
    run(Path("robot_results"))
