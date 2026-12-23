"""Hold the V21 predictor fixed while changing the motion clock."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume_delayed import check_episode, execute, setup
from volume_evidence import feasible, native
from volume_gantry import SHAPE, Shelf
from volume_gantry_verify import bits

SEEDS = range(34000, 34048)
CASES = ("matched", "speed", "jitter")
ARMS = ("forecast", "static", "snapshot", "16")


def frames(s, c, world):
    x, on, off = setup(s)
    clock = np.r_[0, np.random.default_rng(s + 820022).binomial(2, 0.5, 99)].cumsum()
    for t in range(100):
        a = np.zeros(SHAPE, bool)
        for col, rate, (_, amp, period, theta) in zip(
            (6, 17), (1.6, 0.6), world.params, strict=True
        ):
            u = t
            if c == "speed" and t > 18:
                u = 18 + (t - 18) * rate
            if c == "jitter":
                u = clock[t]
            row = 10 + round(amp * np.sin(theta + 2 * np.pi * u / period))
            a[:, row - 4 : row + 5, col : col + 5] = True
        if on <= t < off:
            a[:, :, x] = True
        yield a


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    step = native()
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["seed", "case", "mode", "t", "p", "load", "w", "window", "calls", "fit1", "fit2", "length", "pre", "hit", "placed"]
        )
        for s in SEEDS:
            world = Shelf(s)
            for c in CASES:
                raw = list(frames(s, c, world))
                for m in ARMS:
                    w.writerows(execute(s, c, m, world, raw, step))
            if s % 16 == 0:
                print("recorded", s, flush=True)
    summary(out, out)


def summary(src, out):
    rows = []
    oracle = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in SEEDS:
            world = Shelf(s)
            initial = []
            for c in CASES:
                raw = [bits(a) for a in frames(s, c, world)]
                initial.append(raw[0])
                best = feasible(raw, world.pick, world.place)
                oracle.append({"seed": s, "case": c, "earliest": best})
                for m in ARMS:
                    r = check_episode(it, s, c, m, world, raw)
                    assert not r["placed"] or 0 < best <= r["ticks"]
                    rows.append(r)
            assert len(set(initial)) == 1
            if s % 16 == 0:
                print("checked", s, flush=True)
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    save(out / "oracle.csv", oracle)
    data = {}
    totals = []
    for c, m in itertools.product(CASES, ARMS):
        part = [r for r in rows if r["case"] == c and r["mode"] == m]
        assert [r["seed"] for r in part] == list(SEEDS)
        for key in ("hit", "placed"):
            data[c, m, key] = np.array([r[key] for r in part])
        totals.append(
            {
                "case": c,
                "mode": m,
                **{k: sum(r[k] for r in part) for k in list(part[0])[3:]},
            }
        )
    save(out / "summary.csv", totals)
    tests = []
    boot = np.random.default_rng(22777).integers(len(SEEDS), size=(10000, len(SEEDS)))
    for c in CASES:
        for ref, m in [
            (c, "static"),
            (c, "snapshot"),
            (c, "16"),
            ("matched", "forecast"),
        ]:
            if c == ref and m == "forecast":
                continue
            for key in ("placed", "hit"):
                d = data[c, "forecast", key] - data[ref, m, key]
                lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
                tests.append(
                    {
                        "case": c,
                        "vs_case": ref,
                        "vs_mode": m,
                        "endpoint": key,
                        "mean": d.mean(),
                        "lo": lo,
                        "hi": hi,
                        "positive": int(sum(d > 0)),
                        "negative": int(sum(d < 0)),
                    }
                )
    save(out / "tests.csv", tests)
    print((out / "summary.csv").read_text(), (out / "tests.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
