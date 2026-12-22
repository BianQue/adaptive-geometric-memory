import csv
import random
import sys
import time
from pathlib import Path

import numpy as np

from planner_run import save
from volume import UNIQUE, Geometry, Tunnel, choose, distance

MODES = ("cache", "roi", "rebuild")


def ask_dense(a, pos):
    q = UNIQUE + [4, pos[1], pos[2]]
    ok = (q[:, 1] >= 1) & (q[:, 1] < 47) & (q[:, 2] >= 1) & (q[:, 2] < 35)
    v = np.zeros(len(q), np.uint8)
    v[ok] = distance(a)[tuple(q[ok].T)]
    return v


def reveal():
    m = Geometry("roi")
    a = np.zeros((23, 48, 36), bool)
    for tick, (y, hit, n) in enumerate(
        [(30, 0, 23), (30, 1, 0), (9, 1, 1), (30, 0, 0), (9, 0, 1)]
    ):
        a[5, 9, 18] = hit
        pos = np.array([6, y, 18])
        v, builds = m.query(pos, a)
        assert builds == n and np.array_equal(v, ask_dense(a, pos)), tick
        if y == 9:
            assert v[(UNIQUE == [1, 0, 0]).all(1)].item() == (0 if hit else 36)


def views(seed, case):
    world = Tunnel(seed, "storm" if case == "storm" else "moving")
    for t in range(64):
        x = t + 6
        pos = np.array([x, 24 + round(9 * np.sin(t / 7)), 18])
        view = world.step(t)[x - 4 : x + 19].copy()
        if case == "remote":
            view[:, 1 if pos[1] >= 24 else 46, 18] = t % 2
        yield pos, view


def summarize(path, out):
    with path.open() as f:
        g = list(csv.DictReader(f))
    assert (
        len(g) == len({(r["case"], r["mode"], r["rep"], r["seed"]) for r in g}) == 720
    )
    results = []
    for case in ["moving", "remote", "storm"]:
        for mode in MODES:
            b = [r for r in g if r["case"] == case and r["mode"] == mode]
            times = []
            counts = []
            for i in range(1, 6):
                z = [r for r in b if int(r["rep"]) == i]
                assert {int(r["seed"]) for r in z} == set(range(6100, 6116))
                times.append(sum(int(r["ns"]) for r in z) / 1e6)
                counts.append(sum(int(r["builds"]) for r in z))
            assert len(set(counts)) == 1
            results.append(
                {
                    "case": case,
                    "mode": mode,
                    "builds": counts[0],
                    "median": np.median(times),
                    "min": min(times),
                    "max": max(times),
                }
            )
    save(out / "summary.csv", results)
    print((out / "summary.csv").read_text())


def run(out):
    reveal()
    out.mkdir(exist_ok=False, parents=True)
    rng = random.Random(4352)
    rows = []
    for seed in range(6100, 6116):
        base = None
        for case in ["moving", "remote", "storm"]:
            seq = list(views(seed, case))
            answers = [ask_dense(a, p) for p, a in seq]
            if case == "moving":
                base = answers
            if case == "remote":
                assert np.array_equal(base, answers)
            for rep in range(6):
                for m in rng.sample(list(MODES), 3):
                    model = Geometry(m)
                    ns = 0
                    builds = 0
                    for (pos, a), ref in zip(seq, answers, strict=True):
                        start = time.perf_counter_ns()
                        d, n = model.query(pos, a)
                        cmd = choose(d)
                        ns += time.perf_counter_ns() - start
                        assert np.array_equal(d, ref) and np.array_equal(
                            cmd, choose(ref)
                        )
                        builds += n
                    if rep:
                        rows.append(
                            {
                                "case": case,
                                "seed": seed,
                                "rep": rep,
                                "mode": m,
                                "builds": builds,
                                "ns": ns,
                            }
                        )
    save(out / "runs.csv", rows)
    summarize(out / "runs.csv", out)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
