"""Independent V16 check: reverse wavefronts, box membership and write masks."""

import csv
import gzip
import itertools
import math
import sys
from pathlib import Path

import numpy as np

from planner_run import save

SHAPE = (12, 20, 28)
Z, Y, X = np.indices(SHAPE)


def bits(v):
    return int.from_bytes(np.packbits(v.ravel(), bitorder="little").tobytes(), "little")


EDGES = [
    (bits(i > 0), step, bits(i < limit - 1))
    for i, step, limit in zip((Z, Y, X), (560, 28, 1), SHAPE, strict=True)
]


def ring(v):
    result = 0
    for above, shift, below in EDGES:
        result |= ((v & above) >> shift) | ((v & below) << shift)
    return result


def point(p):
    return 1 << (560 * p[0] + 28 * p[1] + p[2])


def reverse(block, p, w, target):
    allowed = ~block
    start = point(p)
    step = point(w)
    wave = point(target) & allowed
    seen = wave
    last = 0
    while wave and not (wave & start):
        last = wave
        wave = ring(wave) & allowed & ~seen
        seen |= wave
    if not wave or start == wave:
        assert w == p
    else:
        assert step & last and step & ring(start)
    return int(bool(wave))


def audit(src, out):
    out.mkdir(exist_ok=True, parents=True)
    arms = [
        ("direct", 0),
        ("dense", 0),
        *itertools.product(("reject", "one", "two"), (2, 4, 8)),
    ]
    results = []
    edge = bits((Z == 0) | (Z == 11) | (Y == 0) | (Y == 19) | (X == 0) | (X == 27))
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in range(22000, 22064):
            rng = np.random.default_rng(s)
            pick = (2, int(rng.integers(3, 17)), 2)
            place = (2, int(rng.integers(3, 17)), 25)
            shelves = [
                (
                    int(rng.integers(4, 10)),
                    int(rng.integers(3, 6)),
                    int(rng.integers(11, 24)),
                    float(rng.uniform(0, 2 * math.pi)),
                )
                for _ in range(2)
            ]
            frames = []
            for t in range(100):
                world = np.zeros(SHAPE, bool)
                for x, (height, amp, period, phase) in zip(
                    (6, 17), shelves, strict=True
                ):
                    y = 10 + round(amp * math.sin(phase + math.tau * t / period))
                    world |= (Z < height) & (abs(Y - y) <= 4) & (X >= x) & (X < x + 5)
                raw = bits(world)
                frames.append((world, raw, raw | ring(raw) | edge))
            for mode, cap in arms:
                p = (6, 10, 13)
                loaded = False
                cache = [[] for _ in range(12)]
                decisions = paths = misses = pre = 0
                for t in range(100):
                    r = next(it)
                    assert (int(r["seed"]), r["mode"], int(r["cap"]), int(r["t"])) == (
                        s,
                        mode,
                        cap,
                        t,
                    )
                    assert (
                        tuple(int(r[k]) for k in ("z", "y", "x")) == p
                        and bool(int(r["loaded"])) == loaded
                    )
                    w = tuple(int(r[k]) for k in ("nz", "ny", "nx"))
                    assert all(0 <= a < b for a, b in zip(w, SHAPE, strict=True))
                    world, raw, inflated = frames[t]
                    blocked = inflated if loaded else raw
                    pre = int(bool(point(p) & blocked))
                    late = mask = old = checks = 0
                    dirty = []
                    if not pre:
                        v = (
                            world
                            & (abs(Z - p[0]) <= 8)
                            & (abs(Y - p[1]) <= 8)
                            & (abs(X - p[2]) <= 8)
                        )
                        if mode != "direct":
                            keys = [layer.tobytes() for layer in v]
                            for j, key in enumerate(keys):
                                if not any(key):
                                    continue
                                a = cache[j]
                                if key in a:
                                    idx = a.index(key)
                                    checks += len(a) - idx
                                    old += int(idx != len(a) - 1)
                                    a.append(a.pop(idx))
                                else:
                                    checks += len(a)
                                    dirty.append(j)
                            late = int(bool(cap and t and len(dirty) > cap))
                            chosen = (
                                dirty
                                if not late
                                else sorted(dirty, key=lambda z: (abs(z - p[0]), z))[
                                    : 0 if mode == "reject" else cap
                                ]
                            )
                            for j in chosen:
                                mask |= 1 << j
                                if mode != "dense":
                                    cache[j] = (cache[j] + [keys[j]])[
                                        -(2 if mode == "two" else 1) :
                                    ]
                        if not late:
                            observed = bits(v)
                            field = (
                                (observed | ring(observed) | edge)
                                if loaded
                                else observed
                            )
                            paths += reverse(field, p, w, place if loaded else pick)
                            decisions += 1
                        else:
                            assert p == w
                            misses += 1
                    else:
                        assert p == w
                    assert (len(dirty), mask, old, checks, late) == tuple(
                        int(r[k]) for k in ("dirty", "mask", "old", "checks", "late")
                    )
                    hit = int(
                        bool(
                            pre
                            or (point(w) & blocked)
                            or (w == pick and point(w) & inflated)
                        )
                    )
                    goal = int(not hit and loaded and w == place)
                    assert (hit, goal) == (int(r["hit"]), int(r["success"]))
                    p = w
                    loaded = loaded or p == pick
                    if hit or goal:
                        break
                results.append(
                    {
                        "seed": s,
                        "mode": mode,
                        "cap": cap,
                        "ticks": t + 1,
                        "checked_decisions": decisions,
                        "reachable": paths,
                        "withheld": misses,
                        "before_action": pre,
                        "after_action": hit - pre,
                        "placed": goal,
                    }
                )
        assert next(it, None) is None
    assert len(results) == 704
    save(out / "reverse.csv", results)
    totals = []
    for m, b in arms:
        a = [r for r in results if (r["mode"], r["cap"]) == (m, b)]
        assert len(a) == 64
        totals.append(
            {"mode": m, "cap": b, **{k: sum(r[k] for r in a) for k in list(a[0])[3:]}}
        )
    save(out / "reverse_totals.csv", totals)
    print((out / "reverse_totals.csv").read_text(), flush=True)
    print(
        "Checked 704 episodes,",
        sum(r["ticks"] for r in results),
        "ticks,",
        sum(r["checked_decisions"] for r in results),
        "delivered decisions",
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    audit(*map(Path, sys.argv[1:3]))
