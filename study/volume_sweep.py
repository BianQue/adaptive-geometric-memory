import csv
import gzip
import itertools
import math
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from planner_run import save
from volume_gantry import SHAPE, START, Shelf, expand, observe, planner
from volume_gantry_verify import X, Y, Z, bits, point, reverse, ring

SEEDS = range(24000, 24064)
ARMS = ("local", "current", "envelope")


def envelope(shelf):
    result = np.zeros(SHAPE, bool)
    for x, (height, amp, _, _) in zip((6, 17), shelf.params, strict=True):
        result[:height, 6 - amp : 15 + amp, x : x + 5] = True
    return result


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "seed",
                "mode",
                "t",
                "z",
                "y",
                "x",
                "loaded",
                "nz",
                "ny",
                "nx",
                "hit",
                "goal",
            ]
        )
        for s, m in itertools.product(SEEDS, ARMS):
            shelf = Shelf(s)
            union = envelope(shelf)
            p = START
            loaded = False
            for t in range(100):
                a = shelf.frame(t)
                assert not np.any(a & ~union)
                live = expand(a, loaded)
                hit = bool(live[p])
                w = p
                if not hit:
                    v = (
                        observe(a, p)
                        if m == "local"
                        else a
                        if m == "current"
                        else union
                    )
                    w = planner(
                        expand(v, loaded), p, shelf.place if loaded else shelf.pick
                    )
                    hit = bool(live[w] or (w == shelf.pick and expand(a, True)[w]))
                goal = int(not hit and loaded and w == shelf.place)
                writer.writerow([s, m, t, *p, int(loaded), *w, int(hit), goal])
                if hit or goal:
                    break
                p = w
                loaded = loaded or p == shelf.pick
    summary(out, out)


def summary(src, out):
    records = []
    boundary = bits((Z == 0) | (Z == 11) | (Y == 0) | (Y == 19) | (X == 0) | (X == 27))
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s, m in itertools.product(SEEDS, ARMS):
            shelf = Shelf(s)
            fixed = np.zeros(SHAPE, bool)
            for x, (h, amp, _, _) in zip((6, 17), shelf.params, strict=True):
                for offset in range(-amp, amp + 1):
                    fixed |= (
                        (Z < h) & (abs(Y - 10 - offset) <= 4) & (X >= x) & (X < x + 5)
                    )
            assert np.array_equal(fixed, envelope(shelf))
            p = START
            loaded = False
            moves = 0
            for t in range(100):
                r = next(it)
                assert (int(r["seed"]), r["mode"], int(r["t"])) == (s, m, t)
                assert tuple(int(r[k]) for k in ("z", "y", "x", "loaded")) == (
                    *p,
                    int(loaded),
                )
                w = tuple(int(r[k]) for k in ("nz", "ny", "nx"))
                a = np.zeros(SHAPE, bool)
                for x, (h, amp, period, phase) in zip(
                    (6, 17), shelf.params, strict=True
                ):
                    y = 10 + round(amp * math.sin(phase + math.tau * t / period))
                    a |= (Z < h) & (abs(Y - y) <= 4) & (X >= x) & (X < x + 5)
                raw = bits(a)
                fat = raw | ring(raw) | boundary
                actual = fat if loaded else raw
                pre = int(bool(point(p) & actual))
                if not pre:
                    observed = bits(fixed) if m == "envelope" else raw
                    if m == "local":
                        observed &= bits(
                            (abs(Z - p[0]) <= 8)
                            & (abs(Y - p[1]) <= 8)
                            & (abs(X - p[2]) <= 8)
                        )
                    block = (
                        (observed | ring(observed) | boundary) if loaded else observed
                    )
                    reverse(block, p, w, shelf.place if loaded else shelf.pick)
                else:
                    assert p == w
                hit = int(
                    bool(
                        pre
                        or (actual & point(w))
                        or (w == shelf.pick and fat & point(w))
                    )
                )
                goal = int(not hit and loaded and w == shelf.place)
                assert (int(r["hit"]), int(r["goal"])) == (hit, goal)
                moves += int(w != p)
                loaded = loaded or w == shelf.pick
                p = w
                if hit or goal:
                    break
            records.append(
                {
                    "seed": s,
                    "mode": m,
                    "ticks": t + 1,
                    "moves": moves,
                    "before": pre,
                    "after": hit - pre,
                    "success": goal,
                    "timeout": 1 - hit - goal,
                }
            )
        assert next(it, None) is None
    save(out / "episodes.csv", records)
    totals = []
    data = {}
    for m in ARMS:
        a = [r for r in records if r["mode"] == m]
        assert len(a) == 64
        totals.append(
            {
                "mode": m,
                **{k: sum(r[k] for r in a) for k in list(a[0])[2:]},
                "max_moves": max(r["moves"] for r in a),
            }
        )
        data[m] = np.array([r["success"] for r in a])
    save(out / "summary.csv", totals)
    tests = []
    boot = np.random.default_rng(62918).integers(64, size=(10000, 64))
    for a, b in [("envelope", "current"), ("current", "local")]:
        d = data[a] - data[b]
        lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
        pos = int((d > 0).sum())
        neg = int((d < 0).sum())
        tests.append(
            {
                "contrast": a + "-" + b,
                "mean": d.mean(),
                "lo": lo,
                "hi": hi,
                "positive": pos,
                "negative": neg,
                "p": binomtest(pos, pos + neg).pvalue if pos + neg else 1.0,
            }
        )
    save(out / "tests.csv", tests)
    print(
        (out / "summary.csv").read_text(), (out / "tests.csv").read_text(), flush=True
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    run(Path(sys.argv[1]))
