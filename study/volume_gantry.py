"""Discrete gantry with moving shelves; coordinates are height, row, column."""

import csv
import gzip
import heapq
import itertools
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, distance_transform_edt
from scipy.stats import binomtest

from planner_run import save

SHAPE = (12, 20, 28)
SEEDS = range(22000, 22064)
CAPS = (2, 4, 8)
POLICIES = ("reject", "one", "two")
ARMS = [("direct", 0), ("dense", 0), *itertools.product(POLICIES, CAPS)]
START = (6, 10, 13)
STEPS = [(0, 0, -1), (0, 0, 1), (0, -1, 0), (0, 1, 0), (-1, 0, 0), (1, 0, 0)]


class Shelf:
    def __init__(self, s):
        rng = np.random.default_rng(s)
        self.pick = (2, int(rng.integers(3, 17)), 2)
        self.place = (2, int(rng.integers(3, 17)), 25)
        self.params = [
            (
                int(rng.integers(4, 10)),
                int(rng.integers(3, 6)),
                int(rng.integers(11, 24)),
                float(rng.uniform(0, 2 * np.pi)),
            )
            for _ in range(2)
        ]

    def frame(self, t):
        a = np.zeros(SHAPE, bool)
        for x, (height, amp, period, phase) in zip([6, 17], self.params, strict=True):
            y = 10 + round(amp * np.sin(phase + 2 * np.pi * t / period))
            a[:height, y - 4 : y + 5, x : x + 5] = True
        return a


def observe(a, pos):
    v = np.zeros_like(a)
    window = tuple(slice(max(0, k - 8), k + 9) for k in pos)
    v[window] = a[window]
    return v


def expand(a, loaded):
    if not loaded:
        return a
    return binary_dilation(a, border_value=1)


def planner(mask, p, q):
    if mask[p] or mask[q]:
        return p

    def h(v):
        return abs(v[0] - q[0]) + abs(v[1] - q[1]) + abs(v[2] - q[2])

    costs = {p: 0}
    todo = [(h(p), 0, p, p)]
    while todo:
        _, neg, v, first = heapq.heappop(todo)
        if costs[v] != -neg:
            continue
        if v == q:
            return first
        for dz, dy, dx in STEPS:
            z, y, x = w = v[0] + dz, v[1] + dy, v[2] + dx
            g = 1 - neg
            if (
                0 <= z < 12
                and 0 <= y < 20
                and 0 <= x < 28
                and not mask[w]
                and costs.get(w, 99999) > g
            ):
                costs[w] = g
                heapq.heappush(todo, (g + h(w), -g, w, w if v == p else first))
    return p


def from_planes(d, loaded):
    if not loaded:
        return d == 0
    blocked = d <= 1
    blocked[1:] |= d[:-1] == 0
    blocked[:-1] |= d[1:] == 0
    for i in range(3):
        for k in (0, -1):
            blocked[(slice(None),) * i + (k,)] = True
    return blocked


class Memory:
    def __init__(self, mode, cap):
        self.mode = mode
        self.cap = cap
        self.slots = [[] for _ in range(12)]

    def service(self, v, pos, loaded, t):
        if self.mode == "direct":
            return expand(v, loaded), (0, 0, 0, 0)
        current = np.full(SHAPE, 5, np.uint8)
        todo = []
        old = checks = 0
        for j in np.flatnonzero(v.any(axis=(1, 2))).tolist():
            slot = self.slots[j]
            for k, (a, d) in enumerate(slot):
                checks += 1
                if np.array_equal(a, v[j]):
                    current[j] = d
                    slot.insert(0, slot.pop(k))
                    old += int(k > 0)
                    break
            else:
                todo.append(j)
        miss = bool(t and self.cap and len(todo) > self.cap)
        chosen = todo
        if miss:
            chosen = (
                []
                if self.mode == "reject"
                else sorted(todo, key=lambda j: (abs(j - pos[0]), j))[: self.cap]
            )
        mask = 0
        for j in chosen:
            mask |= 1 << j
            a = v[j].copy()
            d = np.rint(distance_transform_edt(~a).clip(max=2) ** 2).astype(np.uint8)
            current[j] = d
            if self.mode != "dense":
                slot = self.slots[j]
                slot.insert(0, (a, d))
                del slot[2 if self.mode == "two" else 1 :]
        return (None if miss else from_planes(current, loaded)), (
            len(todo),
            mask,
            old,
            checks,
        )


def simulate(s, mode, cap):
    world = Shelf(s)
    mem = Memory(mode, cap)
    p = START
    carrying = False
    for t in range(100):
        a = world.frame(t)
        v = observe(a, p)
        before = expand(a, carrying)
        hit = bool(before[p])
        target = world.place if carrying else world.pick
        w = p
        dirty = mask = old = checks = late = 0
        if not hit:
            block, (dirty, mask, old, checks) = mem.service(v, p, carrying, t)
            late = int(block is None)
            if not late:
                assert np.array_equal(block, expand(v, carrying))
                w = planner(block, p, target)
            hit = bool(before[w] or (w == world.pick and expand(a, True)[w]))
        success = bool(not hit and carrying and w == world.place)
        yield [
            s,
            mode,
            cap,
            t,
            *p,
            int(carrying),
            *w,
            dirty,
            mask,
            old,
            checks,
            late,
            int(hit),
            int(success),
        ]
        if hit or success:
            return
        carrying = carrying or w == world.pick
        p = w


def run(out):
    out.mkdir(exist_ok=False, parents=True)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=4) as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "seed",
                "mode",
                "cap",
                "t",
                "z",
                "y",
                "x",
                "loaded",
                "nz",
                "ny",
                "nx",
                "dirty",
                "mask",
                "old",
                "checks",
                "late",
                "hit",
                "success",
            ]
        )
        for s in SEEDS:
            reference = None
            for mode, cap in ARMS:
                trace = list(simulate(s, mode, cap))
                if not cap:
                    state = [r[3:11] + r[15:] for r in trace]
                    assert reference is None or reference == state
                    reference = state
                w.writerows(trace)
            if s % 16 == 15:
                print("finished through", s, flush=True)
    summary(out, out)


def summary(src, out):
    rows = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in SEEDS:
            world = Shelf(s)
            for mode, cap in ARMS:
                prev = None
                residual = misses = builds = hits = checks = active = growth = (
                    violations
                ) = gap = longest = arrivals = 0
                p = START
                loaded = False
                for t in range(100):
                    r = next(it)
                    assert [r[k] for k in ("seed", "mode", "cap", "t")] == list(
                        map(str, [s, mode, cap, t])
                    )
                    assert tuple(int(r[k]) for k in ("z", "y", "x", "loaded")) == (
                        *p,
                        int(loaded),
                    )
                    a = world.frame(t)
                    w = tuple(int(r[k]) for k in ("nz", "ny", "nx"))
                    n, mask, old, ck, l, h, g = (
                        int(r[k])
                        for k in (
                            "dirty",
                            "mask",
                            "old",
                            "checks",
                            "late",
                            "hit",
                            "success",
                        )
                    )
                    if not expand(a, loaded)[p]:
                        v = observe(a, p)
                        b = mask.bit_count()
                        assert l == int(bool(t and cap and n > cap))
                        assert b == (0 if l and mode == "reject" else cap if l else n)
                        assert not l or p == w
                        active += 1
                        if t:
                            builds += b
                            new = int(np.count_nonzero((v != prev).any(axis=(1, 2))))
                            growth += new
                            violations += int(new > 3)
                            if mode in ("one", "two"):
                                assert n <= residual + new
                                if l:
                                    arrivals = arrivals + new if gap else 0
                                    assert arrivals > (gap + 1) * cap - 12
                        prev = v
                        residual = n - b
                        gap = gap + 1 if l else 0
                        longest = max(longest, gap)
                        misses += l
                        hits += old
                        checks += ck
                    else:
                        assert h and n == mask == l == 0
                    p = w
                    loaded = loaded or p == world.pick
                    if h or g:
                        break
                rows.append(
                    {
                        "seed": s,
                        "mode": mode,
                        "cap": cap,
                        "ticks": t + 1,
                        "active": active,
                        "changes": growth,
                        "above3": violations,
                        "transforms": builds,
                        "misses": misses,
                        "longest": longest,
                        "old": hits,
                        "checks": checks,
                        "picked": int(loaded),
                        "hit": h,
                        "success": g,
                        "timeout": 1 - h - g,
                    }
                )
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    totals = []
    by = {}
    for m, c in ARMS:
        group = [r for r in rows if (r["mode"], r["cap"]) == (m, c)]
        totals.append(
            {
                "mode": m,
                "cap": c,
                **{
                    k: (max if k == "longest" else sum)(r[k] for r in group)
                    for k in list(group[0])[3:]
                },
            }
        )
        by[m, c] = np.array([r["success"] for r in group])
    save(out / "summary.csv", totals)
    tests = []
    boot = np.random.default_rng(61732).integers(64, size=(10000, 64))
    for c in CAPS:
        for a, b in [("two", "one"), ("one", "reject"), ("two", "reject")]:
            d = by[a, c] - by[b, c]
            lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
            pos = int((d > 0).sum())
            neg = int((d < 0).sum())
            tests.append(
                {
                    "cap": c,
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
