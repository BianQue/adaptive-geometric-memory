"""V25: vary the physical clock, keeping the two-candidate selector frozen."""

import csv
import gzip
import itertools
import math
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume_evidence import feasible
from volume_gantry import SHAPE, Shelf
from volume_gantry_verify import X, Y, bits
from volume_select import ARMS, HEADER, rollout
from volume_shift import frames as reference
from volume_shift import setup

SEEDS = range(40000, 40048)
CASES = ("matched", "speed", "novel", "reversed")


def schedule(s, c):
    rng = np.random.default_rng(s + 280019)
    switch = int(rng.integers(11, 31))
    rates = (float(rng.uniform(1.2, 1.9)), float(rng.uniform(0.45, 0.85)))
    if c == "matched":
        return 18, (1.0, 1.0)
    if c == "speed":
        return 18, (1.6, 0.6)
    return switch, rates if c == "novel" else rates[::-1]


def scene(s, c, world, check):
    switch, rates = schedule(s, c)
    x, on, off = setup(s)
    for t in range(100):
        a = np.zeros(SHAPE, bool)
        for j, (_, amp, d, theta) in enumerate(world.params):
            if check:
                u = t + (rates[j] - 1) * max(0, t - switch)
                y = 10 + round(amp * math.sin(theta + math.tau * u / d))
                a |= (abs(Y - y) <= 4) & (abs(X - (8 + 11 * j)) <= 2)
            else:
                u = min(t, switch) + rates[j] * max(0, t - switch)
                y = 10 + round(amp * np.sin(theta + 2 * np.pi * u / d))
                left = 6 + 11 * j
                a[:, y - 4 : y + 5, left : left + 5] = True
        if on <= t < off:
            a[:, :, x] = True
        yield a


def run(out):
    out.mkdir(exist_ok=False, parents=True)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(HEADER)
        for s, c in itertools.product(SEEDS, CASES):
            world = Shelf(s)
            raw = list(scene(s, c, world, False))
            for m in ARMS:
                wr.writerows([s, c, m, *r] for r in rollout(m, world, raw))
    summary(out, out)


def summary(src, out):
    rows = []
    schedules = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.reader(f)
        assert next(it) == HEADER
        for s in SEEDS:
            world = Shelf(s)
            stop = min(18, schedule(s, "novel")[0]) + 1
            baseline = None
            for c in CASES:
                switch, rates = schedule(s, c)
                raw = list(scene(s, c, world, True))
                if c in ("matched", "speed"):
                    assert all(
                        np.array_equal(a, b)
                        for a, b in zip(raw, reference(s, c, world), strict=True)
                    )
                best = feasible([bits(a) for a in raw], world.pick, world.place)
                schedules.append(
                    {
                        "seed": s,
                        "case": c,
                        "tick": switch,
                        "rate1": rates[0],
                        "rate2": rates[1],
                        "earliest": best,
                    }
                )
                for m in ARMS:
                    trace = list(rollout(m, world, raw, True))
                    for r in trace:
                        assert next(it) == list(map(str, [s, c, m, *r]))
                    if baseline is None:
                        baseline = trace[:stop]
                    assert trace[:stop] == baseline
                    choices = [r[7] for r in trace if not r[-3]]
                    pre, hit, placed = trace[-1][-3:]
                    assert not placed or 0 < best <= len(trace)
                    rows.append(
                        {
                            "seed": s,
                            "case": c,
                            "mode": m,
                            "ticks": len(trace),
                            "feasible": int(best > 0),
                            "pre": pre,
                            "hit": hit,
                            "placed": placed,
                            "timeout": 1 - hit - placed,
                            "eligible": int(len(choices) > 19),
                            "ever": int(1 in choices),
                        }
                    )
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    save(out / "schedules.csv", schedules)
    totals = []
    scores = {}
    for c, m in itertools.product(CASES, ARMS):
        group = [r for r in rows if (r["case"], r["mode"]) == (c, m)]
        assert [r["seed"] for r in group] == list(SEEDS)
        for k in ("hit", "placed", "timeout"):
            scores[c, m, k] = np.array([r[k] for r in group])
        totals.append(
            {
                "case": c,
                "mode": m,
                **{k: sum(r[k] for r in group) for k in list(group[0])[3:]},
            }
        )
    save(out / "summary.csv", totals)
    tests = []
    boot = np.random.default_rng(68083).integers(len(SEEDS), size=(10000, len(SEEDS)))
    for c, m, k in itertools.product(CASES, ARMS[:2], ("placed", "hit", "timeout")):
        d = scores[c, "auto", k] - scores[c, m, k]
        lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
        tests.append(
            {
                "case": c,
                "vs": m,
                "endpoint": k,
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
