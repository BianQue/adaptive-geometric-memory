"""Choose a predeclared clock from cropped row evidence (V24)."""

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
from volume_intervention import FAST, SLOW, simulate
from volume_shift import frames

SEEDS = range(38000, 38048)
CASES = ("matched", "speed")
ARMS = ("ordinary", "notice", "auto")
LIB = np.array([[TRACK, TRACK], [FAST, SLOW]])
HEADER = [
    "seed",
    "case",
    "mode",
    "tick",
    "pos",
    "load",
    "step",
    "fit1",
    "fit2",
    "length",
    "chosen",
    "cost0",
    "cost1",
    "pre",
    "hit",
    "placed",
]


def decide(scores, mode, t):
    costs = scores.min(axis=2).sum(axis=1)
    selected = (
        int(costs[1] < costs[0])
        if mode == "auto"
        else int(mode == "notice" and t >= 19)
    )
    return selected, costs.tolist()


def rollout(mode, world, raw, check=False):
    scores = np.zeros(LIB.shape[:3], np.int32)
    seen = set()
    p = START
    load = False
    for t, a in enumerate(raw):
        pre = (
            bool(point(p) & inflate(bits(a), load))
            if check
            else bool(expand(a, load)[p])
        )
        w = index(p)
        choice = -1
        costs = [-1, -1]
        length = 0
        ids = [-1, -1]
        if not pre:
            if check:
                occ = bits(a) & bits(
                    (abs(X - p[2]) <= 8) & (abs(Y - p[1]) <= 8) & (abs(Z - p[0]) <= 8)
                )
            else:
                visible, observed = sense(a, p)
                occ = bits(observed)
            for j, x in enumerate(BANDS):
                if abs(x - p[2]) > 8:
                    continue
                seen.add(j)
                if check:
                    rows = range(max(p[1] - 8, 0), min(p[1] + 9, 20))
                    loss = np.array(
                        [
                            sum(
                                bool(occ & point((p[0], y, x))) != (abs(y - u) <= 4)
                                for y in rows
                            )
                            for u in range(5, 16)
                        ]
                    )
                    for k in (0, 1):
                        scores[k, j] += loss[LIB[k, j, :, t] - 5]
                else:
                    expected = abs(np.arange(20) - np.arange(5, 16)[:, None]) <= 4
                    loss = np.count_nonzero(
                        (expected != observed.any(0)[:, x]) & visible.any(0)[:, x],
                        axis=1,
                    )
                    scores[:, j] += loss[LIB[:, j, :, t] - 5]
            choice, costs = decide(scores, mode, t)
            if check and mode == "auto":
                assert choice == min(
                    range(2), key=lambda k: sum(int(scores[k, j].min()) for j in seen)
                )
            for j in seen:
                ids[j] = int(scores[choice, j].argmin())
            blocks = [inflate(occ, load)]
            for h in range(1, min(60, 100 - t)):
                u = occ & EXTERNAL
                for j in seen:
                    y = int(LIB[choice, j, ids[j], t + h])
                    u |= MASK[j][y]
                blocks.append(inflate(u, load))
            target = world.place if load else world.pick
            w, length = temporal(p, target, blocks)
            if check:
                assert checked_path(p, target, blocks, length) == w
        nxt = (w // 560, w // 28 % 20, w % 28)
        fat = load or nxt == world.pick
        hit = pre or (
            bool(point(nxt) & inflate(bits(a), fat))
            if check
            else bool(expand(a, fat)[nxt])
        )
        placed = not hit and load and nxt == world.place
        yield [
            t,
            index(p),
            int(load),
            w,
            *ids,
            length,
            choice,
            *costs,
            int(pre),
            int(hit),
            int(placed),
        ]
        if placed or hit:
            break
        load = load or nxt == world.pick
        p = nxt


def run(out):
    out.mkdir(exist_ok=False, parents=True)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(HEADER)
        for s, c in itertools.product(SEEDS, CASES):
            world = Shelf(s)
            raw = list(frames(s, c, world))
            for m in ARMS:
                wr.writerows([s, c, m, *r] for r in rollout(m, world, raw))
    summary(out, out)


def summary(src, out):
    rows = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.reader(f)
        assert next(it) == HEADER
        for s, c in itertools.product(SEEDS, CASES):
            world = Shelf(s)
            raw = list(frames(s, c, world))
            best = feasible([bits(a) for a in raw], world.pick, world.place)
            for m in ARMS:
                trace = list(rollout(m, world, raw, True))
                for r in trace:
                    assert next(it) == list(map(str, [s, c, m, *r]))
                if m != "auto":
                    ref = list(simulate(s, c, m, world, raw))
                    assert len(ref) == len(trace)
                    for v, r in zip(ref, trace, strict=True):
                        assert v[3:] == r[:7] + r[-3:]
                if m == "ordinary":
                    prefix = trace[:19]
                else:
                    assert trace[:19] == prefix
                choices = [r[7] for r in trace if not r[-3]]
                active = [i for i, v in enumerate(choices) if v]
                pre, hit, placed = trace[-1][-3:]
                assert not placed or 0 < best <= len(trace)
                rows.append(
                    {
                        "seed": s,
                        "case": c,
                        "mode": m,
                        "ticks": len(trace),
                        "pre": pre,
                        "hit": hit,
                        "placed": placed,
                        "timeout": 1 - hit - placed,
                        "eligible": int(len(choices) > 19),
                        "ever": int(bool(active)),
                        "first": active[0] if active else -1,
                        "switches": sum(a != b for a, b in itertools.pairwise(choices)),
                    }
                )
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    totals = []
    scores = {}
    for c, m in itertools.product(CASES, ARMS):
        a = [r for r in rows if (r["case"], r["mode"]) == (c, m)]
        assert [r["seed"] for r in a] == list(SEEDS)
        for k in ("hit", "placed", "timeout"):
            scores[c, m, k] = np.array([r[k] for r in a])
        first = [r["first"] for r in a if r["ever"]]
        totals.append(
            {
                "case": c,
                "mode": m,
                **{k: sum(r[k] for r in a) for k in list(a[0])[3:] if k != "first"},
                "median_first": float(np.median(first)) if first else -1,
            }
        )
    save(out / "summary.csv", totals)
    tests = []
    boot = np.random.default_rng(46891).integers(len(SEEDS), size=(10000, len(SEEDS)))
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
