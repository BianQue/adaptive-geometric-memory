"""Retain local evidence while the target remains reachable (V19)."""

import csv
import gzip
import itertools
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from planner_run import save
from volume_gantry import SHAPE, START, Shelf, expand, observe, planner
from volume_gantry_verify import X, Y, Z, bits, point, reverse, ring

SEEDS = range(28000, 28064)
CASES = ("ordinary", "reopen")
LENGTHS = {
    "current": (1,),
    "four": (4,),
    "sixteen": (16,),
    "all": (100,),
    "adaptive": (100, 16, 4, 1),
}


def choose(last, p, target, loaded, t, mode):
    # Target always differs from p; a stationary first step means unreachable.
    for calls, k in enumerate(LENGTHS[mode], 1):
        union = last > t - k
        w = planner(expand(union, loaded), p, target)
        if w != p:
            break
    return w, k, calls, format(bits(union), "x")


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=4) as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "seed",
                "case",
                "mode",
                "t",
                "z",
                "y",
                "x",
                "loaded",
                "nz",
                "ny",
                "nx",
                "window",
                "calls",
                "mask",
                "pre",
                "hit",
                "placed",
            ]
        )
        for s, c, m in itertools.product(SEEDS, CASES, LENGTHS):
            world = Shelf(s)
            last = np.full(SHAPE, -101, np.int16)
            p = START
            loaded = False
            for t in range(100):
                a = world.frame(t)
                if c == "reopen" and t < 9 + s % 13:
                    a[:, :, 9] = True
                live = expand(a, loaded)
                pre = bool(live[p])
                w, k, calls, mask = p, 0, 0, "0"
                if not pre:
                    last[observe(a, p)] = t
                    w, k, calls, mask = choose(
                        last, p, world.place if loaded else world.pick, loaded, t, m
                    )
                hit = bool(pre or live[w] or (w == world.pick and expand(a, True)[w]))
                placed = bool(not hit and loaded and w == world.place)
                writer.writerow(
                    [
                        s,
                        c,
                        m,
                        t,
                        *p,
                        int(loaded),
                        *w,
                        k,
                        calls,
                        mask,
                        int(pre),
                        int(hit),
                        int(placed),
                    ]
                )
                if hit or placed:
                    break
                loaded = loaded or w == world.pick
                p = w
    summary(out, out)


def summary(src, out):
    rows = []
    selected = Counter()
    boundary = bits((Z == 0) | (Z == 11) | (Y == 0) | (Y == 19) | (X == 0) | (X == 27))
    door = bits(X == 9)
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in SEEDS:
            rng = np.random.default_rng(s)
            pick = (2, int(rng.integers(3, 17)), 2)
            place = (2, int(rng.integers(3, 17)), 25)
            params = [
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
                for x, (h, amp, period, phase) in zip((6, 17), params, strict=True):
                    y = 10 + round(amp * math.sin(phase + math.tau * t / period))
                    raw |= bits((Z < h) & (abs(Y - y) <= 4) & (X >= x) & (X < x + 5))
                frames.append(raw)
            for c, m in itertools.product(CASES, LENGTHS):
                p = START
                loaded = False
                history = []
                plans = holds = backoffs = moves = 0
                for t, raw in enumerate(frames):
                    r = next(it)
                    assert (int(r["seed"]), r["case"], r["mode"], int(r["t"])) == (
                        s,
                        c,
                        m,
                        t,
                    )
                    assert tuple(int(r[k]) for k in ("z", "y", "x", "loaded")) == (
                        *p,
                        int(loaded),
                    )
                    w = tuple(int(r[k]) for k in ("nz", "ny", "nx"))
                    assert all(0 <= j < k for j, k in zip(w, SHAPE, strict=True))
                    if c == "reopen" and t < s % 13 + 9:
                        raw |= door
                    fat = raw | ring(raw) | boundary
                    live = fat if loaded else raw
                    pre = int(bool(point(p) & live))
                    calls = k = union = 0
                    if pre:
                        assert p == w
                    else:
                        history.append(
                            raw
                            & bits(
                                (abs(Z - p[0]) <= 8)
                                & (abs(Y - p[1]) <= 8)
                                & (abs(X - p[2]) <= 8)
                            )
                        )
                        dest = place if loaded else pick
                        assert dest != p
                        for calls, k in enumerate(LENGTHS[m], 1):
                            union = 0
                            for obs in history[-k:]:
                                union |= obs
                            blocked = (
                                (union | ring(union) | boundary) if loaded else union
                            )
                            # A rejected window must have no path even if a shorter one succeeds.
                            if calls < int(r["calls"]):
                                assert not reverse(blocked, p, p, dest)
                            else:
                                ok = reverse(blocked, p, w, dest)
                                assert ok or calls == len(LENGTHS[m])
                                break
                        selected[c, m, k, calls] += 1
                        plans += calls
                        holds += int(w == p)
                        moves += int(w != p)
                        backoffs += int(calls > 1)
                    assert (k, calls, union) == (
                        int(r["window"]),
                        int(r["calls"]),
                        int(r["mask"], 16),
                    )
                    hit = int(
                        bool(pre or live & point(w) or (w == pick and fat & point(w)))
                    )
                    placed = int(not hit and loaded and w == place)
                    assert (pre, hit, placed) == tuple(
                        int(r[j]) for j in ("pre", "hit", "placed")
                    )
                    p = w
                    loaded = loaded or p == pick
                    if hit or placed:
                        break
                rows.append(
                    {
                        "seed": s,
                        "case": c,
                        "mode": m,
                        "ticks": t + 1,
                        "moves": moves,
                        "plans": plans,
                        "holds": holds,
                        "backoffs": backoffs,
                        "pre": pre,
                        "hit": hit,
                        "placed": placed,
                        "timeout": 1 - hit - placed,
                    }
                )
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    save(
        out / "windows.csv",
        [
            {"case": c, "mode": m, "window": k, "calls": j, "decisions": n}
            for (c, m, k, j), n in sorted(selected.items())
        ],
    )
    totals = []
    data = {}
    for c, m in itertools.product(CASES, LENGTHS):
        a = [r for r in rows if r["case"] == c and r["mode"] == m]
        assert [r["seed"] for r in a] == list(SEEDS)
        totals.append(
            {"case": c, "mode": m, **{k: sum(r[k] for r in a) for k in list(a[0])[3:]}}
        )
        data[c, m] = np.array([r["placed"] for r in a])
    save(out / "summary.csv", totals)
    tests = []
    boot = np.random.default_rng(8191).integers(64, size=(10000, 64))

    def report(label, d):
        lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
        tests.append(
            {
                "contrast": label,
                "mean": d.mean(),
                "lo": lo,
                "hi": hi,
                "positive": int((d > 0).sum()),
                "negative": int((d < 0).sum()),
            }
        )

    a, b = [data[c, "all"] - data[c, "current"] for c in CASES]
    report("ordinary:all-current", a)
    report("reopen:all-current", b)
    report("interaction:ordinary-reopen", a - b)
    for c in CASES:
        report(c + ":adaptive-all", data[c, "adaptive"] - data[c, "all"])
    for m in list(LENGTHS)[:-1]:
        report(
            "paired:adaptive-" + m,
            sum(data[c, "adaptive"] - data[c, m] for c in CASES) / 2,
        )
    save(out / "tests.csv", tests)
    save(
        out / "sensitivity.csv",
        [
            {
                "contrast": r["contrast"],
                "discordant": r["positive"] + r["negative"],
                "sign_p": binomtest(r["positive"], r["positive"] + r["negative"]).pvalue
                if r["positive"] + r["negative"]
                else 1.0,
            }
            for r in tests
        ],
    )
    print(
        (out / "summary.csv").read_text(), (out / "tests.csv").read_text(), flush=True
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    run(Path(sys.argv[1]))
