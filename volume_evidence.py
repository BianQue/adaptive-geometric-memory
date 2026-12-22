"""V20: current free-space evidence, recency and path feasibility."""

import csv
import ctypes as ct
import gzip
import itertools
import platform
import sys
from pathlib import Path
from time import perf_counter_ns as clock

import numpy as np
from scipy.stats import binomtest

from planner_run import save
from volume_gantry import SHAPE, START, Shelf, expand
from volume_gantry_verify import X, Y, Z, bits, point, ring

SEEDS = range(30000, 30048)
CASES = ("ordinary", "reopen", "tall", "tall_reopen")
FIXED = (1, 4, 8, 12, 16, 20, 24, 32, 48, 100)
ARMS = (*map(str, FIXED), "backoff", "overwrite", "clear4", "rescue")
EDGE = bits((Z == 0) | (Z == 11) | (Y == 0) | (Y == 19) | (X == 0) | (X == 27))


def native():
    lib = ct.CDLL(
        str(
            Path(
                "rerun/occupancy.dll"
                if sys.platform == "win32"
                else "rerun/occupancy.so"
            ).resolve()
        )
    )
    step = lib.next_step
    step.restype = ct.c_size_t
    step.argtypes = [
        np.ctypeslib.ndpointer(dtype=np.bool_, shape=SHAPE, flags="C_CONTIGUOUS"),
        ct.c_size_t,
        ct.c_size_t,
    ]
    return step


def index(p):
    return p[0] * 560 + p[1] * 28 + p[2]


def boards(s, c, world):
    for t in range(100):
        a = world.frame(t)
        if c.startswith("tall"):
            a[:] = a[0]
        if c.endswith("reopen") and t < 9 + s % 13:
            a[:, :, 9] = True
        yield a


def sense(a, p):
    visible = np.zeros(SHAPE, bool)
    visible[tuple(slice(max(0, i - 8), i + 9) for i in p)] = True
    return visible, a & visible


def simulate(arm, world, frames, step):
    p = START
    loaded = False
    start = clock()
    last = np.full(SHAPE, -101, np.int16)
    misses = np.zeros(SHAPE, np.uint8) if arm == "clear4" else None
    windows = (
        (100, 16, 4, 1) if arm == "backoff" else (int(arm) if arm.isdigit() else 100,)
    )
    initial = clock() - start
    for t, a in enumerate(frames):
        live = expand(a, loaded)
        pre = bool(live[p])
        w = p
        calls = removed = elapsed = mask = 0
        if not pre:
            visible, occ = sense(a, p)
            q = world.place if loaded else world.pick
            start = clock()
            last[occ] = t
            if arm == "overwrite":
                last[visible & ~occ] = -101
            elif arm == "clear4":
                misses[occ] = 0
                misses[visible & ~occ] += 1
                last[misses >= 4] = -101
            for calls, k in enumerate(windows, 1):
                history = last > t - k
                i = step(expand(history, loaded), index(p), index(q))
                if i != index(p):
                    break
            if arm == "rescue" and i == index(p):
                erase = history & visible & ~occ
                removed = int(erase.sum())
                if removed:
                    calls += 1
                    last[erase] = -101
                    history = last >= 0
                    i = step(expand(history, loaded), index(p), index(q))
            w = (i // 560, i // 28 % 20, i % 28)
            elapsed = clock() - start
            mask = bits(history)
        hit = bool(pre or live[w] or (w == world.pick and expand(a, True)[w]))
        placed = bool(not hit and loaded and w == world.place)
        yield (
            [
                t,
                index(p),
                int(loaded),
                index(w),
                calls,
                removed,
                int(pre),
                int(hit),
                int(placed),
                format(mask, "x"),
            ],
            elapsed + (initial if not t else 0),
        )
        if hit or placed:
            break
        loaded = loaded or w == world.pick
        p = w


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    step = native()
    order = np.random.default_rng(19172)
    times = []
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(
            ["seed", "case", "mode", "t", "p", "load", "w", "calls", "removed", "pre", "hit", "placed", "mask"]
        )
        for s, c in itertools.product(SEEDS, CASES):
            world = Shelf(s)
            frames = list(boards(s, c, world))
            for j, m in enumerate(order.permutation(ARMS).tolist()):
                elapsed = 0
                for row, ns in simulate(m, world, frames, step):
                    wr.writerow([s, c, m, *row])
                    elapsed += ns
                times.append(
                    {"seed": s, "case": c, "mode": m, "order": j, "ns": elapsed}
                )
            if s % 8 == 0 and c == CASES[-1]:
                print("through", s, flush=True)
    save(out / "time.csv", times)
    (out / "host.txt").write_text(
        f"{platform.platform()} {platform.machine()} Python {platform.python_version()} NumPy {np.__version__}\n"
    )
    summary(out, out)


def inflate(mask, load):
    return mask | ring(mask) | EDGE if load else mask


def feasible(frames, pick, place):
    empty = point(START)
    payload = 0
    for t, a in enumerate(frames):
        full = inflate(a, True)
        empty &= ~a
        payload &= ~full
        empty = (empty | ring(empty)) & ~a
        payload = (payload | ring(payload) | (empty & point(pick))) & ~full
        empty &= ~point(pick)
        if payload & point(place):
            return t + 1
    return 0


def first(block, p, q):
    wave = seen = point(q) & ~block
    src = point(p)
    while wave:
        choices = wave & ring(src)
        if choices and not src & block:
            return (choices & -choices).bit_length() - 1
        wave = ring(wave) & ~block & ~seen
        seen |= wave
    return index(p)


def verify(it, s, c, m, world, frames):
    p = START
    load = False
    past = []
    belief = 0
    strikes = [0] * 4
    calls = deleted = holds = 0
    for t, a in enumerate(frames):
        r = next(it)
        assert [s, c, m, t, index(p), int(load)] == [
            int(r["seed"]),
            r["case"],
            r["mode"],
            int(r["t"]),
            int(r["p"]),
            int(r["load"]),
        ]
        live = inflate(a, load)
        pre = bool(point(p) & live)
        n = erase = selected = 0
        i = index(p)
        if not pre:
            visible = bits(
                (abs(Z - p[0]) <= 8) & (abs(Y - p[1]) <= 8) & (abs(X - p[2]) <= 8)
            )
            seen = a & visible
            free = visible & ~seen
            past.append(seen)
            q = world.place if load else world.pick
            if m == "overwrite":
                belief = (belief & ~visible) | seen
            elif m == "clear4":
                strikes = [
                    (v & ~visible) | (u & free)
                    for v, u in zip(strikes, [belief, *strikes[:-1]], strict=True)
                ]
                belief = (belief | seen) & ~strikes[-1]
            else:
                belief |= seen
            windows = (
                (100, 16, 4, 1) if m == "backoff" else (int(m) if m.isdigit() else 100,)
            )
            for n, k in enumerate(windows, 1):
                selected = belief
                if m.isdigit() or m == "backoff":
                    selected = 0
                    for v in past[-k:]:
                        selected |= v
                i = first(inflate(selected, load), p, q)
                if i != index(p):
                    break
            if m == "rescue" and i == index(p) and belief & free:
                erase = (belief & free).bit_count()
                belief &= ~free
                selected = belief
                n += 1
                i = first(inflate(selected, load), p, q)
            holds += int(i == index(p))
        assert (n, erase, i, selected) == (
            int(r["calls"]),
            int(r["removed"]),
            int(r["w"]),
            int(r["mask"], 16),
        )
        p = (i // 560, i // 28 % 20, i % 28)
        hit = (
            pre
            or bool(point(p) & live)
            or (p == world.pick and bool(point(p) & inflate(a, True)))
        )
        placed = not hit and load and p == world.place
        assert [int(pre), int(hit), int(placed)] == [
            int(r[f]) for f in ["pre", "hit", "placed"]
        ]
        load = load or p == world.pick
        calls += n
        deleted += erase
        if hit or placed:
            break
    return {
        "seed": s,
        "case": c,
        "mode": m,
        "ticks": t + 1,
        "plans": calls,
        "holds": holds,
        "rescue_deleted": deleted,
        "pre": int(pre),
        "hit": int(hit),
        "placed": int(placed),
        "timeout": int(not hit and not placed),
    }


def summary(src, out):
    rows = []
    reach = []
    order = np.random.default_rng(19172)
    with gzip.open(src / "trace.csv.gz", "rt") as f, (src / "time.csv").open() as g:
        it = csv.DictReader(f)
        times = csv.DictReader(g)
        for s, c in itertools.product(SEEDS, CASES):
            world = Shelf(s)
            frames = []
            for t in range(100):
                raw = 0
                for x, (h, a, d, theta) in zip((6, 17), world.params, strict=True):
                    y = 10 + round(a * np.sin(theta + 2 * np.pi * t / d))
                    raw |= bits(
                        (Z < (12 if c.startswith("tall") else h))
                        & (abs(Y - y) <= 4)
                        & (X >= x)
                        & (X < x + 5)
                    )
                if c.endswith("reopen") and t < 9 + s % 13:
                    raw |= bits(X == 9)
                frames.append(raw)
            earliest = feasible(frames, world.pick, world.place)
            reach.append({"seed": s, "case": c, "earliest": earliest})
            for j, m in enumerate(order.permutation(ARMS).tolist()):
                r = verify(it, s, c, m, world, frames)
                assert not r["placed"] or 0 < earliest <= r["ticks"]
                tr = next(times)
                assert [s, c, m, j] == [
                    int(tr["seed"]),
                    tr["case"],
                    tr["mode"],
                    int(tr["order"]),
                ]
                rows.append({**r, "ns": int(tr["ns"])})
        assert next(it, None) is None and next(times, None) is None
    save(out / "oracle.csv", reach)
    save(out / "episodes.csv", rows)
    totals = []
    data = {}
    for c, m in itertools.product(CASES, ARMS):
        part = [r for r in rows if r["case"] == c and r["mode"] == m]
        assert [r["seed"] for r in part] == list(SEEDS)
        data[c, m] = np.array([r["placed"] for r in part])
        totals.append(
            {
                "case": c,
                "mode": m,
                **{k: sum(r[k] for r in part) for k in list(part[0])[3:]},
            }
        )
    save(out / "summary.csv", totals)
    diffs = []
    boot = np.random.default_rng(60971).integers(len(SEEDS), size=(10000, len(SEEDS)))
    for m in ARMS[:-1]:
        d = sum(data[c, "rescue"] - data[c, m] for c in CASES) / 4
        lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
        pos, neg = int(sum(d > 0)), int(sum(d < 0))
        prob = (
            binomtest(pos, pos + neg, alternative="greater").pvalue
            if pos + neg
            else 1.0
        )
        diffs.append(
            {
                "versus": m,
                "mean": d.mean(),
                "lo": lo,
                "hi": hi,
                "positive": pos,
                "negative": neg,
                "p": prob,
            }
        )
    save(out / "tests.csv", diffs)
    print(
        (out / "summary.csv").read_text(), (out / "tests.csv").read_text(), flush=True
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
