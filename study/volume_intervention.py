"""V23: change clock information, not the physical trajectory."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume_delayed import BANDS, EXTERNAL, MASK, TRACK, checked_path, temporal
from volume_evidence import feasible, index, inflate, sense
from volume_gantry import START, Shelf, expand
from volume_gantry_verify import X, Y, Z, bits, point
from volume_shift import frames

SEEDS = range(36000, 36048)
CASES = ("matched", "speed")
ARMS = ("ordinary", "announced", "notice")


def tracks(rate):
    t = np.arange(160)
    t = np.minimum(t, 18) + np.maximum(0, t - 18) * rate
    amp, period, ph = np.array(
        list(itertools.product(range(3, 6), range(11, 24), range(48)))
    ).T
    return (
        10
        + np.rint(
            amp[:, None]
            * np.sin(2 * np.pi * (t[None, :] / period[:, None] + ph[:, None] / 48))
        )
    ).astype(np.int16)


FAST, SLOW = tracks(1.6), tracks(0.6)
assert np.array_equal(FAST[:, :19], TRACK[:, :19]) and np.array_equal(
    SLOW[:, :19], TRACK[:, :19]
)


def simulate(s, c, mode, world, raw, verify=False):
    load = False
    p = START
    scores = [None, None]
    for t, a in enumerate(raw):
        pre = (
            bool(point(p) & inflate(bits(a), load))
            if verify
            else bool(expand(a, load)[p])
        )
        w = index(p)
        ids = [-1, -1]
        length = 0
        informed = mode == "announced" or (mode == "notice" and t >= 19)
        models = (FAST, SLOW) if informed else (TRACK, TRACK)
        if not pre:
            if verify:
                vis = bits(
                    (abs(X - p[2]) <= 8) & (abs(Y - p[1]) <= 8) & (abs(Z - p[0]) <= 8)
                )
                occ = vis & bits(a)
            else:
                v, o = sense(a, p)
                occ = bits(o)
            for j, x in enumerate(BANDS):
                if abs(x - p[2]) <= 8:
                    if verify:
                        rows = range(max(p[1] - 8, 0), min(20, p[1] + 9))
                        costs = np.array(
                            [
                                sum(
                                    bool(occ & point((p[0], y, x))) != (abs(z - y) <= 4)
                                    for y in rows
                                )
                                for z in range(5, 16)
                            ]
                        )
                    else:
                        costs = np.count_nonzero(
                            (
                                (abs(np.arange(20) - np.arange(5, 16)[:, None]) <= 4)
                                != o.any(0)[:, x]
                            )
                            & v.any(0)[:, x],
                            axis=1,
                        )
                    scores[j] = (0 if scores[j] is None else scores[j]) + costs[
                        models[j][:, t] - 5
                    ]
                if scores[j] is not None:
                    ids[j] = int(np.argmin(scores[j]))
            q = world.place if load else world.pick
            blocks = [inflate(occ, load)]
            for h in range(1, min(60, 100 - t)):
                pred = occ & EXTERNAL
                for j, i in enumerate(ids):
                    if i >= 0:
                        pred |= MASK[j][int(models[j][i, t + h])]
                blocks.append(inflate(pred, load))
            w, length = temporal(p, q, blocks)
            if verify:
                assert w == checked_path(p, q, blocks, length)
        nxt = (w // 560, w // 28 % 20, w % 28)
        if verify:
            hit = pre or bool(point(nxt) & inflate(bits(a), load or nxt == world.pick))
        else:
            hit = pre or bool(expand(a, load or nxt == world.pick)[nxt])
        placed = not hit and load and nxt == world.place
        yield [
            s,
            c,
            mode,
            t,
            index(p),
            int(load),
            w,
            *ids,
            length,
            int(pre),
            int(hit),
            int(placed),
        ]
        if placed or hit:
            break
        p = nxt
        load = load or p == world.pick


def run(out):
    out.mkdir(exist_ok=False, parents=True)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(["seed", "case", "mode", "t", "p", "load", "w", "fit1", "fit2", "length", "pre", "hit", "placed"])
        for s, c in itertools.product(SEEDS, CASES):
            world = Shelf(s)
            raw = list(frames(s, c, world))
            for m in ARMS:
                wr.writerows(simulate(s, c, m, world, raw))
    summary(out, out)


def summary(src, out):
    results = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.reader(f)
        next(it)
        for s, c in itertools.product(SEEDS, CASES):
            world = Shelf(s)
            raw = list(frames(s, c, world))
            best = feasible([bits(a) for a in raw], world.pick, world.place)
            common = None
            for m in ARMS:
                trace = list(simulate(s, c, m, world, raw, True))
                for row in trace:
                    assert next(it) == list(map(str, row))
                prefix = [r[3:] for r in trace[:19]]
                if m == "ordinary":
                    common = prefix
                if m == "notice":
                    assert prefix == common
                pre, hit, placed = trace[-1][-3:]
                assert not placed or 0 < best <= len(trace)
                results.append(
                    {
                        "seed": s,
                        "case": c,
                        "mode": m,
                        "feasible": int(best > 0),
                        "ticks": len(trace),
                        "pre": pre,
                        "hit": hit,
                        "placed": placed,
                        "timeout": 1 - hit - placed,
                    }
                )
        assert next(it, None) is None
    save(out / "episodes.csv", results)
    data = {}
    totals = []
    for c, m in itertools.product(CASES, ARMS):
        part = [r for r in results if r["case"] == c and r["mode"] == m]
        assert [r["seed"] for r in part] == list(SEEDS)
        for k in ("placed", "hit"):
            data[c, m, k] = np.array([r[k] for r in part])
        totals.append(
            {
                "case": c,
                "mode": m,
                **{k: sum(r[k] for r in part) for k in list(part[0])[3:]},
            }
        )
    save(out / "summary.csv", totals)
    boot = np.random.default_rng(85923).integers(48, size=(10000, 48))
    tests = []
    for m, k in itertools.product(ARMS[1:], ("placed", "hit")):
        a, b = [data[c, m, k] - data[c, "ordinary", k] for c in CASES]
        for label, d in [("matched", a), ("speed", b), ("interaction", b - a)]:
            lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
            tests.append(
                {
                    "case": label,
                    "mode": m,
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
