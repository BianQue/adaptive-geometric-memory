"""Delayed cuts and matched temporal predictors in the full-height transfer task."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume_evidence import boards, feasible, first, index, inflate, native, sense
from volume_gantry import SHAPE, START, Shelf, expand
from volume_gantry_verify import X, Y, Z, bits, point, ring

SEEDS = range(32000, 32064)
CASES = ("open", "late")
SIMPLE = ("all", "16", "overwrite", "backoff", "shortcut")
PRED = ("forecast", "static", "snapshot")
ARMS = SIMPLE + PRED
BANDS = (8, 19)


def setup(s):
    rng = np.random.default_rng(991177 + s)
    x, on, duration = [int(rng.integers(a, b)) for a, b in ((4, 7), (2, 6), (6, 19))]
    return x, on, on + duration


def frames(s, c, world):
    x, on, off = setup(s)
    for t, a in enumerate(boards(s, "tall", world)):
        if c == "late" and on <= t < off:
            a[:, :, x] = True
        yield a


def cross(initial):
    return bool(expand(initial, True)[:, :, 3:13].all(axis=(0, 1)).any())


def review_probe(src, dest):
    counts = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        for (s, c, m), group in itertools.groupby(
            csv.DictReader(f), lambda r: (int(r["seed"]), r["case"], r["mode"])
        ):
            if m != "adaptive":
                continue
            a = Shelf(s).frame(0)
            if c == "reopen":
                a[:, :, 9] = True
            cut = cross(sense(a, START)[1])
            tested = short = errors = 0
            for r in group:
                if int(r["pre"]):
                    continue
                k = 16 if cut and int(r["loaded"]) and int(r["x"]) <= 10 else 100
                tested += 1
                short += int(k == 16)
                errors += int(k != int(r["window"]))
            counts.append(
                {
                    "seed": s,
                    "case": c,
                    "cut": int(cut),
                    "decisions": tested,
                    "short": short,
                    "errors": errors,
                }
            )
    assert len(counts) == 128
    save(dest / "shortcut_v19.csv", counts)


def library():
    amp, d, ph = np.array(
        list(itertools.product(range(3, 6), range(11, 24), range(48)))
    ).T
    return (
        10
        + np.rint(
            amp[:, None]
            * np.sin(
                2 * np.pi * (np.arange(160)[None, :] / d[:, None] + ph[:, None] / 48)
            )
        )
    ).astype(np.int16)


TRACK = library()
MASK = [
    {y: bits((abs(Y - y) <= 4) & (abs(X - x) <= 2)) for y in range(5, 16)}
    for x in BANDS
]
EXTERNAL = bits(((X < 6) | (X > 10)) & ((X < 17) | (X > 21)))
# At x=6 the temporary section can overlap the first band; retain measured excess.
EXTERNAL |= bits(X == 6)


def fitting(scores, visible, occ, t, mode):
    ids = []
    for j, x in enumerate(BANDS):
        vis = visible.any(axis=0)[:, x]
        obs = occ.any(axis=0)[:, x]
        if mode == "snapshot":
            scores[j] = None
        if vis.any():
            y = np.arange(20)
            loss = np.count_nonzero(
                ((abs(y - np.arange(5, 16)[:, None]) <= 4) != obs) & vis, axis=1
            )
            if scores[j] is None:
                scores[j] = np.zeros(len(TRACK), np.int32)
            scores[j] += loss[TRACK[:, t] - 5]
        ids.append(-1 if scores[j] is None else int(scores[j].argmin()))
    return ids


def predicted(occ, ids, t, mode, loaded):
    extra = occ & EXTERNAL
    for h in range(min(60, 100 - t)):
        if h == 0:
            yield inflate(occ, loaded)
            continue
        at = t if mode == "static" else t + h
        a = extra
        for j, i in enumerate(ids):
            if i >= 0:
                a |= MASK[j][int(TRACK[i, at])]
        yield inflate(a, loaded)


def temporal(p, q, stream):
    source = point(p)
    dest = point(q)
    wave = source
    blocked = []
    for b in stream:
        wave &= ~b
        wave = (wave | ring(wave)) & ~b
        blocked.append(b)
        if wave & dest:
            back = dest
            for w in reversed(blocked[1:]):
                last = back & ~w
                back = (last | ring(last)) & ~w
            options = back & ~blocked[0] & (source | ring(source))
            assert options
            return (options & -options).bit_length() - 1, len(blocked)
        if not wave:
            break
    return index(p), 0


def execute(s, c, m, world, raw, step):
    p = START
    load = False
    past = np.full(SHAPE, -101, np.int16)
    scores = [None, None]
    for t, a in enumerate(raw):
        pre = bool(expand(a, load)[p])
        ids = [-1, -1]
        k = length = calls = 0
        i = index(p)
        if not pre:
            v, o = sense(a, p)
            if t == 0:
                cut = cross(o)
            q = world.place if load else world.pick
            if m in PRED:
                ids = fitting(scores, v, o, t, m)
                i, length = temporal(p, q, predicted(bits(o), ids, t, m, load))
                calls = 1
            else:
                past[o] = t
                if m == "overwrite":
                    past[v & ~o] = -101
                short = m == "16" or (m == "shortcut" and cut and load and p[2] <= 10)
                windows = (100, 16, 4, 1) if m == "backoff" else (16 if short else 100,)
                for calls, k in enumerate(windows, 1):
                    i = step(expand(past > t - k, load), index(p), index(q))
                    if i != index(p):
                        break
        w = (i // 560, i // 28 % 20, i % 28)
        hit = (
            pre
            or bool(expand(a, load)[w])
            or (w == world.pick and bool(expand(a, True)[w]))
        )
        placed = not hit and load and w == world.place
        yield [
            s,
            c,
            m,
            t,
            index(p),
            int(load),
            i,
            k,
            calls,
            *ids,
            length,
            int(pre),
            int(hit),
            int(placed),
        ]
        if hit or placed:
            break
        p = w
        load = load or p == world.pick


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


def checked_path(p, q, blocks, length):
    # Carry all possible first actions as separate reachability sets.
    src = point(p)
    options = (src | ring(src)) & ~blocks[0]
    choices = {}
    while options:
        bit = options & -options
        choices[bit.bit_length() - 1] = bit
        options ^= bit
    goal = point(q)
    for h, b in enumerate(blocks):
        if h:
            for i, v in choices.items():
                v &= ~b
                choices[i] = (v | ring(v)) & ~b
        for i, v in choices.items():
            if v & goal:
                assert length == h + 1
                return i
    assert length == 0
    return index(p)


def check_episode(it, s, c, m, world, raw):
    p = START
    load = False
    hist = []
    memory = 0
    plans = holds = 0
    loss = [None, None]
    for t, a in enumerate(raw):
        r = next(it)
        assert (
            int(r["seed"]),
            r["case"],
            r["mode"],
            int(r["t"]),
            int(r["p"]),
            int(r["load"]),
        ) == (s, c, m, t, index(p), int(load))
        live = inflate(a, load)
        pre = bool(point(p) & live)
        i = index(p)
        k = n = length = 0
        ids = [-1, -1]
        if not pre:
            vis = bits(
                (abs(X - p[2]) <= 8) & (abs(Y - p[1]) <= 8) & (abs(Z - p[0]) <= 8)
            )
            occ = vis & a
            hist.append(occ)
            q = world.place if load else world.pick
            if not t:
                thick = inflate(occ, True)
                cut = any((thick & bits(X == x)) == bits(X == x) for x in range(3, 13))
            if m in PRED:
                for j, x in enumerate(BANDS):
                    if m == "snapshot":
                        loss[j] = None
                    if abs(x - p[2]) <= 8:
                        ys = range(max(0, p[1] - 8), min(20, p[1] + 9))
                        row = [bool(occ & point((p[0], y, x))) for y in ys]
                        costs = np.array(
                            [
                                sum(
                                    b != (abs(y - u) <= 4)
                                    for y, b in zip(ys, row, strict=True)
                                )
                                for u in range(5, 16)
                            ]
                        )
                        loss[j] = (0 if loss[j] is None else loss[j]) + costs[
                            TRACK[:, t] - 5
                        ]
                    if loss[j] is not None:
                        ids[j] = int(np.argmin(loss[j]))
                length = int(r["length"])
                i = checked_path(p, q, list(predicted(occ, ids, t, m, load)), length)
                n = 1
            else:
                memory = (memory & ~vis if m == "overwrite" else memory) | occ
                short = m == "16" or (m == "shortcut" and load and p[2] <= 10 and cut)
                for n, k in enumerate(
                    (100, 16, 4, 1) if m == "backoff" else (16 if short else 100,), 1
                ):
                    blocked = memory
                    if k != 100:
                        blocked = 0
                        for old in hist[-k:]:
                            blocked |= old
                    i = first(inflate(blocked, load), p, q)
                    if i != index(p):
                        break
            plans += n
            holds += int(i == index(p))
        assert [
            int(r[f]) for f in ["w", "window", "calls", "fit1", "fit2", "length"]
        ] == [i, k, n, *ids, length]
        p = (i // 560, i // 28 % 20, i % 28)
        hit = (
            pre
            or bool(point(p) & live)
            or (p == world.pick and bool(point(p) & inflate(a, True)))
        )
        placed = not hit and load and p == world.place
        assert [int(r[f]) for f in ["pre", "hit", "placed"]] == [
            int(pre),
            int(hit),
            int(placed),
        ]
        load = load or p == world.pick
        if hit or placed:
            break
    return {
        "seed": s,
        "case": c,
        "mode": m,
        "ticks": t + 1,
        "plans": plans,
        "holds": holds,
        "pre": int(pre),
        "hit": int(hit),
        "placed": int(placed),
        "timeout": int(not hit and not placed),
    }


def summary(src, out):
    rows = []
    oracle = []
    review_probe(Path("volume_results/reopen"), out)
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in SEEDS:
            world = Shelf(s)
            initial = []
            for c in CASES:
                raw = [bits(a) for a in frames(s, c, world)]
                initial.append(raw[0])
                best = feasible(raw, world.pick, world.place)
                x, on, off = setup(s)
                oracle.append(
                    {
                        "seed": s,
                        "case": c,
                        "column": x,
                        "on": on,
                        "off": off,
                        "earliest": best,
                    }
                )
                for m in ARMS:
                    r = check_episode(it, s, c, m, world, raw)
                    assert not r["placed"] or 0 < best <= r["ticks"]
                    rows.append(r)
            assert initial[0] == initial[1]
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
    boot = np.random.default_rng(59991).integers(len(SEEDS), size=(10000, len(SEEDS)))
    for m, alt in [
        ("backoff", "shortcut"),
        ("backoff", "16"),
        ("backoff", "overwrite"),
        ("forecast", "static"),
        ("forecast", "snapshot"),
    ]:
        for key in ("placed", "hit"):
            d = sum(data[c, m, key] - data[c, alt, key] for c in CASES) / 2
            lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
            tests.append(
                {
                    "mode": m,
                    "vs": alt,
                    "endpoint": key,
                    "mean": d.mean(),
                    "lo": lo,
                    "hi": hi,
                    "wins": int(sum(d > 0)),
                    "losses": int(sum(d < 0)),
                }
            )
    save(out / "tests.csv", tests)
    print((out / "summary.csv").read_text(), (out / "tests.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
