import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from memory import cells, tile_reader
from precision import draw, test_scene
from scenes import oracle
from workload import LIMIT, fit, query, trace, validate_depth, workload
from workload_data import DYNAMIC, EXTERNAL, WASHINGTON, load
from workload_run import scene_run, write

REST = [s for s in WASHINGTON if s not in EXTERNAL]
PLANES = np.arange(600, 2701, 300)


def compact(z):
    validate_depth(z)
    cell = cells(z, 8, 8)
    rank = np.searchsorted(PLANES, cell.min(-1))
    symbols = np.where(rank == 8, 512, rank * 64 + cell.argmin(-1)).ravel()
    padded = np.pad(symbols, (0, (-len(symbols)) % 7)).reshape(-1, 7)
    return (
        (padded.astype(np.uint64) * (np.uint64(513) ** np.arange(7, dtype=np.uint64)))
        .sum(1)
        .astype("<u8")
        .tobytes()
    )


def expand(buf):
    x = np.frombuffer(buf, "<u8")[:, None]
    states = (
        ((x // (np.uint64(513) ** np.arange(7, dtype=np.uint64))) % 513)
        .ravel()[:4800]
        .reshape(30, 40, 4)
    )
    words = (states << np.arange(0, 40, 10, dtype=np.uint64)).sum(-1)
    return words.astype("<u8").view(np.uint8).reshape(30, 40, 8)[:, :, :5].copy()


def bounds(scene):
    frames = list(load(scene))
    result = []
    for i in range(4, 16):
        old, z = [v[-1] for v in frames[2 * i : 2 * i + 2]]
        q = workload(old, f"{scene}/{i}/audit")
        w = trace(z, q)
        grid = np.unique(np.r_[0, np.arange(1, 16), w.right, LIMIT])
        e = fit(w, 16, grid)
        result.append(
            {
                "scene": scene,
                "pair": i,
                "floor": (w.right == w.left).sum(),
                "opt16": w.reads(e).sum(),
                "candidate_count": len(grid),
            }
        )
    return result


def verify(scene):
    ids, audit = scene_run(scene)
    _, precision = test_scene(scene)
    frames = list(load(scene))
    checks = []
    for i in range(16):
        old, z = [v[-1] for v in frames[2 * i : 2 * i + 2]]
        q = draw(old, f"{scene}/{i}", "planes", "audit")
        truth = [oracle(z, a) <= a.reach for a in q]
        buf = compact(z)
        assert len(buf) == 5488
        grid = np.r_[0, PLANES + 1, LIMIT].astype(np.uint16)
        c, ans, _ = query(expand(buf), grid, q, tile_reader(z))
        assert np.array_equal(ans, truth) and np.array_equal(
            c, trace(z, q).reads(np.arange(LIMIT + 1))
        )
        checks.append(
            {
                "scene": scene,
                "pair": i,
                "n": len(c),
                "reads": c.sum(),
                "bytes": len(buf),
                "errors": (ans != truth).sum(),
            }
        )
    return ids, audit, precision, checks


def run(out, jobs):
    out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(jobs) as workers:
        floor = [r for chunk in workers.map(bounds, DYNAMIC + EXTERNAL) for r in chunk]
        blocks = list(workers.map(verify, REST))
    ids, audit, pairs, checks = (
        [r for chunk in parts for r in chunk] for parts in zip(*blocks)
    )
    old = set()
    for name in ["frames", "repeat"]:
        with Path(f"workload_results/{name}.csv").open() as f:
            old.update(r["raster"] for r in csv.DictReader(f))
    hashes = {r["raster"] for r in ids}
    print("UW distinct, shared with previous:", len(hashes), len(hashes & old))
    for stem, rows in zip(
        ["floor", "uw_frames", "uw_audit", "uw_precision", "uw_support"],
        [floor, ids, audit, pairs, checks],
    ):
        p = out / (stem + ".csv")
        write(p, rows)
        src = Path("workload_results") / p.name
        if p.resolve() != src.resolve():
            assert p.read_bytes() == src.read_bytes(), stem
    for domain in [DYNAMIC, EXTERNAL]:
        print(
            domain[0],
            [
                (k, sum(r[k] for r in floor if r["scene"] in domain))
                for k in ("floor", "opt16")
            ],
        )
    print(
        "track",
        [
            (
                label,
                sum(
                    r["reads"]
                    for r in audit
                    if r["model"] == label and r["law"] == "track"
                ),
            )
            for label in ["cell", "mean", "coarse"]
        ],
    )
    for task in ["change", "planes"]:
        g = [r for r in pairs if r["task"] == task]
        print(
            task,
            [
                (label, sum(r["reads"] for r in g if r["arm"] == label))
                for label in ["cell6", "cell8", "fit6", "support"]
            ],
            sum(r["reads"] for r in g if r["selected"]),
        )
    print("compact", sum(r["reads"] for r in checks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("rerun/workload"))
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    run(args.out, args.jobs)
