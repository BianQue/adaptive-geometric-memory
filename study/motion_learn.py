import csv
import gzip
import hashlib
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume_delayed import BANDS, EXTERNAL, MASK, checked_path, temporal
from volume_evidence import feasible, index, inflate, sense
from volume_gantry import START, Shelf, expand
from volume_gantry_verify import X, Y, Z, bits, point
from volume_select import LIB, rollout
from volume_unseen import scene

SEEDS = range(42000, 42048)
CASES = ("novel", "reversed")
MODES = ("hold", "velocity", "ar", "cumulative", "auto", "future")


class Row:
    def __init__(self):
        self.history = []
        self.gram = np.zeros((2, 2))
        self.rhs = np.zeros(2)
        self.count = 0

    def update(self, t, visible, positive, mode, fit=True):
        if not visible.any():
            return
        prior = self.history[-1][1] + 10 if self.history else 10

        def rank(c):
            errors = np.count_nonzero(
                visible & ((abs(np.arange(20) - c) <= 4) != positive)
            )
            return errors, abs(prior - c), c

        z = min(range(5, 16), key=rank) - 10
        self.history.append((t, z))
        if fit and len(self.history) >= 3 and self.history[-3][0] == t - 2:
            vec = np.array([self.history[-2][1], self.history[-3][1]], float)
            discount = 0.85 if mode == "ar" else 1.0
            self.gram = discount * self.gram + np.outer(vec, vec)
            self.rhs = discount * self.rhs + vec * z
            self.count += 1

    def predict(self, t, limit, mode):
        if not self.history:
            return None
        time, cur = self.history[-1]
        prev = (
            self.history[-2][1]
            if len(self.history) > 1 and self.history[-2][0] == time - 1
            else cur
        )
        v = cur - prev
        fit = np.linalg.solve(self.gram + 0.2 * np.eye(2), self.rhs)
        trace = [cur + 10]
        for h in range(1, limit + t - time):
            x = cur
            if mode == "velocity":
                x += v
            if mode in ("ar", "cumulative") and self.count:
                x = fit[0] * cur + fit[1] * prev
            prev, cur = cur, max(-5.0, min(5.0, x))
            trace.append(10 + round(cur))
        return trace[t - time :]


def make_blocks(t, obs, visible, load, rows, mode, fit=True):
    steps = min(60, 100 - t)
    current = bits(obs)
    forecasts = []
    for row, x in zip(rows, BANDS, strict=True):
        row.update(t, visible.any(0)[:, x], obs.any(0)[:, x], mode, fit)
        forecasts.append(row.predict(t, steps, mode))
    blocks = [inflate(current, load)]
    for h in range(1, steps):
        block = current & EXTERNAL
        for j, seq in enumerate(forecasts):
            if seq is not None:
                block |= MASK[j][seq[h]]
        blocks.append(inflate(block, load))
    return blocks


def episode(raw, pick, place, mode, verify=False, *, intervention=None):
    p, load = START, False
    rows = [Row(), Row()]
    if mode == "auto":
        from types import SimpleNamespace

        it = iter(rollout(mode, SimpleNamespace(pick=pick, place=place), raw, verify))
    for t, a in enumerate(raw):
        pre = (
            bool(point(p) & inflate(bits(a), load))
            if verify
            else bool(expand(a, load)[p])
        )
        i = index(p)
        length = 0
        digest = "-"
        if mode == "auto":
            r = next(it)
            assert r[:3] == [t, index(p), int(load)]
        if not pre:
            if verify:
                vis = (abs(X - p[2]) <= 8) & (abs(Y - p[1]) <= 8) & (abs(Z - p[0]) <= 8)
                obs = vis & a
            else:
                vis, obs = sense(a, p)
            if mode == "future":
                blocks = [inflate(bits(v), load) for v in raw[t : t + 60]]
            elif mode == "auto":
                current = bits(obs)
                blocks = [inflate(current, load)]
                for h in range(1, min(60, 100 - t)):
                    block = current & EXTERNAL
                    for j, idx in enumerate(r[4:6]):
                        if idx >= 0:
                            block |= MASK[j][int(LIB[r[7], j, idx, t + h])]
                    blocks.append(inflate(block, load))
            else:
                active, fit = mode, True
                if intervention is not None:
                    switch, policy = intervention
                    if t > switch:
                        fit = policy != "frozen"
                        if policy == "cumulative":
                            active = "cumulative"
                blocks = make_blocks(t, obs, vis, load, rows, active, fit)
            q = place if load else pick
            i, length = temporal(p, q, blocks)
            if verify:
                assert checked_path(p, q, blocks, length) == i
            if mode == "auto":
                assert (i, length) == (r[3], r[6])
            digest = hashlib.sha256(
                b"".join(b.to_bytes(840, "little") for b in blocks)
            ).hexdigest()
        nxt = (i // 560, i // 28 % 20, i % 28)
        fat = load or nxt == pick
        hit = pre or (
            bool(point(nxt) & inflate(bits(a), fat))
            if verify
            else bool(expand(a, fat)[nxt])
        )
        placed = not hit and load and nxt == place
        yield [
            t,
            index(p),
            int(load),
            i,
            length,
            digest,
            sum(row.count for row in rows),
            int(pre),
            int(hit),
            int(placed),
        ]
        if placed or hit:
            break
        p, load = nxt, fat


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with gzip.open(out / "trace.csv.gz", "wt", newline="") as f:
        wr = csv.writer(f, lineterminator="\n")
        wr.writerow(
            [
                "seed",
                "case",
                "mode",
                "tick",
                "pos",
                "load",
                "step",
                "length",
                "prediction",
                "fitted",
                "pre",
                "hit",
                "placed",
            ]
        )
        for s, c in itertools.product(SEEDS, CASES):
            w = Shelf(s)
            raw = list(scene(s, c, w, False))
            for m in MODES:
                wr.writerows([s, c, m, *r] for r in episode(raw, w.pick, w.place, m))
    summary(out, out)


def summary(src, out):
    rows = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.reader(f)
        next(it)
        for s, c in itertools.product(SEEDS, CASES):
            w = Shelf(s)
            raw = list(scene(s, c, w, True))
            earliest = feasible([bits(x) for x in raw], w.pick, w.place)
            for m in MODES:
                for r in episode(raw, w.pick, w.place, m, True):
                    assert next(it) == list(map(str, [s, c, m, *r]))
                pre, hit, placed = r[-3:]
                assert not placed or 0 < earliest <= r[0] + 1
                rows.append(
                    {
                        "seed": s,
                        "case": c,
                        "mode": m,
                        "ticks": r[0] + 1,
                        "fitted": r[6],
                        "pre": pre,
                        "hit": hit,
                        "placed": placed,
                        "timeout": 1 - hit - placed,
                        "feasible": int(earliest > 0),
                    }
                )
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    totals = []
    data = {}
    for c, m in itertools.product(CASES, MODES):
        g = [r for r in rows if (r["case"], r["mode"]) == (c, m)]
        assert [r["seed"] for r in g] == list(SEEDS)
        totals.append(
            {"case": c, "mode": m, **{k: sum(r[k] for r in g) for k in list(g[0])[3:]}}
        )
        for k in ("placed", "hit", "timeout"):
            data[c, m, k] = np.array([r[k] for r in g])
    save(out / "summary.csv", totals)
    boot = np.random.default_rng(271828).integers(48, size=(10000, 48))
    tests = []
    for c, m, k in itertools.product(CASES, MODES, ("placed", "hit", "timeout")):
        if m == "ar":
            continue
        d = data[c, "ar", k] - data[c, m, k]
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
    print((out / "summary.csv").read_text(), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
