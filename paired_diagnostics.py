"""Post hoc exposure counts and timing strata; no new measurements."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from depth_stream import TUM, read_movie
from planner_run import save

ROOT = Path("volume_results")


def voxel():
    from scipy.ndimage import binary_dilation

    from voxel_service import BALL, SHAPE, propose, roi

    with (ROOT / "voxel_service/ticks.csv").open() as f:
        rows = list(csv.DictReader(f))
    mixed = []
    for scene in TUM:
        frames, _, _ = read_movie(scene, 640)
        before = None
        group = {
            (int(r["t"]), int(r["rep"]), r["mode"]): r
            for r in rows
            if r["scene"] == scene
        }
        for t in range(320, 639):
            z = frames[t]
            y, x = np.nonzero((z > 0) & (z < 3200))
            d = z[y, x].astype(int)
            current = np.zeros(SHAPE, bool)
            current[
                40 + (2 * x - 639) * d // 52500,
                30 + (2 * y - 479) * d // 52500,
                d // 50,
            ] = True
            if before is not None:
                for rep in range(3):
                    a = group[t, rep, "incremental"]
                    b = group[t, rep, "paired"]
                    if not int(a["local"]) or not int(a["remote"]):
                        continue
                    p = np.unravel_index(int(a["pre"]), SHAPE)
                    h = roi(p, 3)
                    q = roi(p, 1)
                    inner = tuple(
                        slice(v.start - w.start, v.stop - w.start)
                        for v, w in zip(q, h, strict=True)
                    )
                    old, now = [
                        binary_dilation(arr[h], BALL)[inner]
                        for arr in (before, current)
                    ]
                    touched = binary_dilation(before[h] != current[h], BALL)[
                        inner
                    ].any()
                    target = (60, 40, 44) if (t - 321) % 160 < 80 else (20, 20, 44)
                    moved = propose(old, p, target) != propose(now, p, target)
                    mixed.append(
                        {
                            "scene": scene,
                            "rep": rep,
                            "t": t,
                            "touch": int(touched),
                            "query": int(np.any(old != now)),
                            "proposal": int(moved),
                            "active": int(a["proposal"] != a["pre"]),
                            "first": int(int(a["order"]) < int(b["order"])),
                            "delta_ns": int(a["ns"]) - int(b["ns"]),
                            "slack_ns": int(a["budget"]) - int(a["ns"]),
                        }
                    )
            before = current
    for rep in range(3):
        g = [r for r in mixed if r["rep"] == rep]
        print(
            rep,
            len(g),
            [sum(r[k] for r in g) for k in ["touch", "query", "proposal", "active"]],
        )
    print(
        "mixed medians ns",
        [
            np.median([r["delta_ns"] for r in mixed if i is None or i == r["first"]])
            for i in [None, 1, 0]
        ],
        "positive",
        sum(r["delta_ns"] > 0 for r in mixed),
    )
    return mixed


def prefixes():
    from volume_unseen import schedule

    rows = []
    with gzip.open(ROOT / "motion_learn/trace.csv.gz", "rt") as f:
        groups = {
            k: list(g)
            for k, g in itertools.groupby(
                csv.DictReader(f), lambda r: (int(r["seed"]), r["case"], r["mode"])
            )
        }
    for s, c, m in itertools.product(
        range(42000, 42048), ["novel", "reversed"], ["hold", "velocity"]
    ):
        switch = schedule(s, c)[0]
        ar = groups[s, c, "ar"]
        base = groups[s, c, m]
        t = next(
            (
                i
                for i, (x, y) in enumerate(zip(ar, base, strict=False))
                if x["step"] != y["step"]
            ),
            -1,
        )
        rows.append(
            {
                "seed": s,
                "case": c,
                "vs": m,
                "switch": switch,
                "first": t,
                "pre": int(0 <= t <= switch),
            }
        )
    for c, m in itertools.product(["novel", "reversed"], ["hold", "velocity"]):
        print(c, m, sum(r["pre"] for r in rows if r["case"] == c and r["vs"] == m))
    return rows


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=False, parents=True)
    save(out / "prefix.csv", prefixes())
    save(out / "mixed.csv", voxel())
