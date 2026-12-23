from pathlib import Path

import numpy as np

from memory import build, decide, plan, tile_reader
from robot_analysis import D, metric_depth, write
from robot_integral import joins
from scenes import Query


def exhaustive(out):
    path = sorted((D / "ur").rglob("depth_m.npy"))[0]
    z = metric_depth(np.load(path, allow_pickle=False))
    fixtures = [(z, Query(360, 640, 11, 500)), (z, Query(102, 101, 23, 410))]
    synthetic = np.full((48, 48), 1400, np.uint16)
    synthetic[17, 17] = 0
    synthetic[20, 20] = 1172
    synthetic[25, 25] = 1172
    fixtures.extend(
        [(synthetic, Query(24, 24, 8, 1172)), (synthetic, Query(17, 17, 11, 1200))]
    )
    tied = np.full((64, 64), 1400, np.uint16)
    tied[24, 40] = 1199
    tied[40, 24] = 1199
    shifted = tied.copy()
    shifted[24, 40] = 1200
    for a in (tied, shifted):
        a[32, 32] = 1240
        fixtures.append((a, Query(32, 32, 10, 1201)))
    rows = []
    for k, (grid, q) in enumerate(fixtures):
        estimate = joins(grid, [q])
        c = int(grid[q.y, q.x]) or 2000
        edges = np.arange(1, 32769, dtype=float)
        edges[0] = 0
        edges[-1] = np.inf
        p = (
            np.diff(
                np.clip((edges / c - 0.88) / 0.115, 0, 1)
                + np.clip((edges / c - 1.005) / 0.115, 0, 1)
            )
            * 0.5
        )
        f = np.diff(np.clip(np.log(np.maximum(edges, 1) / 400) / np.log(20), 0, 1))
        for method in ("zeros", "point10"):
            index = build(grid, method)
            counts = []
            for i in range(1, 32768, 1024):
                qs = [
                    Query(q.y, q.x, q.radius, v) for v in range(i, min(i + 1024, 32768))
                ]
                counts.extend(
                    decide(query, w, tile_reader(grid))[1]
                    for query, w in zip(qs, plan(qs, index, method))
                )
            empirical = np.array([np.sum(p * counts), np.sum(f * counts)])
            error = np.max(abs(empirical - estimate[method]))
            assert error < 1e-11
            rows.append(
                dict(
                    fixture=k,
                    method=method,
                    thresholds=len(counts),
                    near=round(float(empirical[0]), 12),
                    far=round(float(empirical[1]), 12),
                    max_error=round(float(error), 12),
                )
            )
    write(out / "reach_check.csv", rows)
    print(rows)


if __name__ == "__main__":
    exhaustive(Path("robot_results"))
