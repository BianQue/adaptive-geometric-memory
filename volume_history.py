"""Causal local occupancy histories for the discrete transfer task."""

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

SEEDS = range(26000, 26128)
ARMS = ("current", "four", "sixteen", "all", "overhead")
WINDOW = {"current": 1, "four": 4, "sixteen": 16, "all": 100}


def overhead(p, target):
    z, y, x = p
    if (x, y) == (target[2], target[1]):
        return z - 1, y, x
    if z < 10:
        return z + 1, y, x
    if x != target[2]:
        return z, y, x + (1 if x < target[2] else -1)
    return z, y + (1 if y < target[1] else -1), x


def simulate(seed, mode):
    world = Shelf(seed)
    last = np.full(SHAPE, -101, dtype=np.int16)
    pos = START
    loaded = False
    for t in range(100):
        a = world.frame(t)
        live = expand(a, loaded)
        pre = bool(live[pos])
        step = pos
        footprint = 0
        if not pre:
            target = world.place if loaded else world.pick
            if mode == "overhead":
                step = overhead(pos, target)
            else:
                last[observe(a, pos)] = t
                union = last > t - WINDOW[mode]
                footprint = bits(union)
                step = planner(expand(union, loaded), pos, target)
        hit = bool(pre or live[step] or (step == world.pick and expand(a, True)[step]))
        placed = bool(not hit and loaded and step == world.place)
        yield [
            seed,
            mode,
            t,
            *pos,
            int(loaded),
            *step,
            int(pre),
            int(hit),
            int(placed),
            format(footprint, "x"),
        ]
        if hit or placed:
            break
        loaded = loaded or step == world.pick
        pos = step


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=4) as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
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
                "pre",
                "hit",
                "placed",
                "observed_union",
            ]
        )
        for s, m in itertools.product(SEEDS, ARMS):
            w.writerows(simulate(s, m))
    summary(out, out)


def summary(src, out):
    rows = []
    edge = bits((Z == 0) | (Z == 11) | (Y == 0) | (Y == 19) | (X == 0) | (X == 27))
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in SEEDS:
            rng = np.random.default_rng(s)
            pick = (2, int(rng.integers(3, 17)), 2)
            place = (2, int(rng.integers(3, 17)), 25)
            shelves = [
                (
                    int(rng.integers(4, 10)),
                    int(rng.integers(3, 6)),
                    int(rng.integers(11, 24)),
                    float(rng.uniform(0, math.tau)),
                )
                for _ in range(2)
            ]
            frames = []
            for t in range(100):
                raw = 0
                for x, (h, amp, period, phase) in zip((6, 17), shelves, strict=True):
                    y = 10 + round(amp * math.sin(phase + math.tau * t / period))
                    raw |= bits((Z < h) & (abs(Y - y) <= 4) & (X >= x) & (X < x + 5))
                frames.append((raw, raw | ring(raw) | edge))
            for m in ARMS:
                history = []
                p = START
                loaded = False
                moves = waits = excess = retained = 0
                for t, (raw, fat) in enumerate(frames):
                    r = next(it)
                    assert (int(r["seed"]), r["mode"], int(r["t"])) == (s, m, t)
                    assert tuple(int(r[k]) for k in ("z", "y", "x", "loaded")) == (
                        *p,
                        int(loaded),
                    )
                    w = tuple(int(r[k]) for k in ("nz", "ny", "nx"))
                    assert all(0 <= a < b for a, b in zip(w, SHAPE, strict=True))
                    live = fat if loaded else raw
                    pre = int(bool(point(p) & live))
                    union = 0
                    if pre:
                        assert w == p
                    else:
                        goal = place if loaded else pick
                        if m == "overhead":
                            path = [
                                (10, p[1], p[2]),
                                (10, p[1], goal[2]),
                                (10, goal[1], goal[2]),
                                goal,
                            ]
                            if p[1:] == goal[1:]:
                                path = [goal]
                            waypoint = next(q for q in path if q != p)
                            assert w == tuple(
                                a + int(b > a) - int(b < a)
                                for a, b in zip(p, waypoint, strict=True)
                            )
                        else:
                            obs = raw & bits(
                                (abs(Z - p[0]) <= 8)
                                & (abs(Y - p[1]) <= 8)
                                & (abs(X - p[2]) <= 8)
                            )
                            history.append(obs)
                            length = {
                                "current": 1,
                                "four": 4,
                                "sixteen": 16,
                                "all": len(history),
                            }[m]
                            for v in history[-length:]:
                                union |= v
                            excess += int(union != obs)
                            retained += (union & ~obs).bit_count()
                            reverse(
                                union | ring(union) | edge if loaded else union,
                                p,
                                w,
                                goal,
                            )
                        moves += int(w != p)
                        waits += int(w == p)
                    assert union == int(r["observed_union"], 16)
                    hit = int(
                        bool(pre or live & point(w) or (w == pick and fat & point(w)))
                    )
                    success = int(not hit and loaded and w == place)
                    assert (pre, hit, success) == tuple(
                        int(r[k]) for k in ("pre", "hit", "placed")
                    )
                    loaded = loaded or w == pick
                    p = w
                    if hit or success:
                        break
                rows.append(
                    {
                        "seed": s,
                        "mode": m,
                        "ticks": t + 1,
                        "moves": moves,
                        "waits": waits,
                        "extra_ticks": excess,
                        "extra_cells": retained,
                        "pre": pre,
                        "post": hit - pre,
                        "hit": hit,
                        "placed": success,
                        "timeout": 1 - hit - success,
                    }
                )
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    data = {}
    totals = []
    for m in ARMS:
        a = [r for r in rows if r["mode"] == m]
        assert [r["seed"] for r in a] == list(SEEDS)
        totals.append(
            {
                "mode": m,
                **{k: sum(r[k] for r in a) for k in list(a[0])[2:]},
                "max_moves": max(r["moves"] for r in a),
            }
        )
        for metric in ("placed", "hit", "timeout"):
            data[m, metric] = np.array([r[metric] for r in a])
    save(out / "summary.csv", totals)
    boot = np.random.default_rng(28195).integers(len(SEEDS), size=(10000, len(SEEDS)))
    tests = []
    for m, k in itertools.product(ARMS[1:], ("placed", "hit", "timeout")):
        d = data[m, k] - data["current", k]
        pos = int((d > 0).sum())
        neg = int((d < 0).sum())
        lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
        tests.append(
            {
                "contrast": m + "-current",
                "endpoint": k,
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
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
