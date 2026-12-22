"""V35. Paired post-prefix interventions and autonomous policies."""

import csv
import gzip
import hashlib
import itertools
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from motion_learn import Row
from planner_run import save
from volume_delayed import BANDS, EXTERNAL, MASK, temporal
from volume_evidence import index, inflate, sense
from volume_gantry import START, Shelf, expand
from volume_gantry_verify import bits
from volume_unseen import scene, schedule

TRAIN = range(52000, 52016)
TEST = range(54000, 54048)
CASES = ("matched", "novel", "reversed")
NEW = ("rls", "segment", "reservoir")
PAIRS = ("ar", *NEW)
MODES = tuple(m + suffix for m in PAIRS for suffix in ("", "_frozen")) + (
    "cumulative",
    "velocity",
    *(m + "_whole" for m in NEW),
)
OUTCOMES = ("placed", "hit", "timeout")
FIELDS = [
    "tick",
    "pos",
    "load",
    "step",
    "length",
    "left",
    "right",
    "pred1",
    "pred2",
    "fits",
    "alarms",
    "parameters",
    "state",
    "pre",
    "hit",
    "placed",
]
RNG = np.random.default_rng(35001)
W = RNG.normal(0, 0.16, (16, 16))
U = RNG.uniform(-1, 1, 16)


def recur(h, z):
    return np.tanh(W @ h + U * (z / 5))


def prior():
    # Development inputs are local row estimates at a fixed central camera.
    features, labels = [], []
    for seed in TRAIN:
        rows = [Row(), Row()]
        hidden = [np.zeros(16), np.zeros(16)]
        for t, a in enumerate(scene(seed, "matched", Shelf(seed), False)):
            vis, obs = sense(a, START)
            for j, x in enumerate(BANDS):
                rows[j].update(t, vis.any(0)[:, x], obs.any(0)[:, x], "ar", False)
                z = rows[j].history[-1][1]
                if t:
                    features.append(hidden[j])
                    labels.append(z / 5)
                hidden[j] = recur(hidden[j], z)
    X = np.array(features)
    return np.linalg.solve(X.T @ X + 0.1 * np.eye(16), X.T @ labels)


class Model(Row):
    def __init__(self, kind, initial):
        super().__init__()
        self.kind = kind
        self.weights = initial.copy() if kind == "reservoir" else np.array([1.0, 0.0])
        self.P = np.eye(2) * 5
        self.hidden = np.zeros(16)
        self.score = 0.0
        self.alarms = self.samples = 0

    def see(self, t, vis, obs, fit):
        self.update(t, vis, obs, self.kind, fit and self.kind in ("ar", "cumulative"))
        h = self.history
        if not h or h[-1][0] != t:
            return "-"
        z = h[-1][1]
        contiguous = len(h) >= 2 and h[-2][0] == t - 1
        if self.kind == "reservoir":
            if not contiguous:
                self.hidden.fill(0)
            elif fit:
                error = z / 5 - self.weights @ self.hidden
                self.weights += (
                    0.25 * error * self.hidden / (0.1 + self.hidden @ self.hidden)
                )
                self.count += 1
            self.hidden = recur(self.hidden, z)
        if self.kind in ("rls", "segment") and len(h) >= 3 and h[-3][0] == t - 2:
            x = np.array([h[-2][1], h[-3][1]], float)
            error = z - self.weights @ x
            if self.kind == "segment" and self.samples >= 4:
                self.score = max(0.0, self.score + abs(error) - 0.8)
                if self.score >= 2.5:
                    self.score = 0.0
                    self.alarms += 1
                    if fit:
                        self.gram.fill(0)
                        self.rhs.fill(0)
                        self.samples = 0
            if fit:
                if self.kind == "rls":
                    v = self.P @ x
                    gain = v / (0.95 + x @ v)
                    self.weights += gain * error
                    self.P = (self.P - np.outer(gain, v)) / 0.95
                else:
                    self.gram += np.outer(x, x)
                    self.rhs += x * z
                    self.weights = np.linalg.solve(
                        self.gram + 0.2 * np.eye(2), self.rhs
                    )
                    self.samples += 1
                self.count += 1
        return z + 10

    def forecast(self, t, n):
        if self.kind not in NEW:
            return self.predict(t, n, self.kind)
        if not self.history:
            return None
        last, cur = self.history[-1]
        prev = (
            self.history[-2][1]
            if len(self.history) > 1 and self.history[-2][0] == last - 1
            else cur
        )
        hidden = self.hidden
        seq = [cur + 10]
        for _ in range(n + t - last - 1):
            y = (
                5 * (self.weights @ hidden)
                if self.kind == "reservoir"
                else self.weights[0] * cur + self.weights[1] * prev
            )
            prev, cur = cur, max(-5.0, min(5.0, y))
            if self.kind == "reservoir":
                hidden = recur(hidden, cur)
            seq.append(10 + round(cur))
        return seq[t - last :]


def digest(arrays):
    return hashlib.sha256(b"".join(a.tobytes() for a in arrays)).hexdigest()[:24]


def encode(seq):
    return "-" if seq is None else "".join(format(i, "x") for i in seq)


def episode(raw, pick, place, mode, switch, initial):
    kind = mode.split("_")[0]
    rows = [Model("ar" if kind == "cumulative" else kind, initial) for _ in BANDS]
    shadow = kind in NEW and not mode.endswith("_whole")
    driver = [Row(), Row()] if shadow else rows
    p, load = START, False
    for t, a in enumerate(raw):
        pre = bool(expand(a, load)[p])
        step, length = index(p), 0
        centres, seqs = ["-", "-"], [None, None]
        if not pre:
            visible, obs = sense(a, p)
            vis, occ = visible.any(0), obs.any(0)
            n = min(60, 100 - t)
            for j, x in enumerate(BANDS):
                r = rows[j]
                if kind == "cumulative" and t > switch:
                    r.kind = "cumulative"
                fit = not mode.endswith("_frozen") or t <= switch
                centres[j] = r.see(t, vis[:, x], occ[:, x], fit)
                if shadow and t <= switch:
                    driver[j].update(t, vis[:, x], occ[:, x], "ar")
                    seqs[j] = driver[j].predict(t, n, "ar")
                else:
                    seqs[j] = r.forecast(t, n)
            now = bits(obs)
            blocks = [inflate(now, load)]
            for h in range(1, n):
                b = now & EXTERNAL
                for j, seq in enumerate(seqs):
                    if seq is not None:
                        b |= MASK[j][seq[h]]
                blocks.append(inflate(b, load))
            step, length = temporal(p, place if load else pick, blocks)
        nxt = step // 560, step // 28 % 20, step % 28
        fat = load or nxt == pick
        hit = pre or bool(expand(a, fat)[nxt])
        placed = not hit and load and nxt == place
        params = digest(
            v
            for r in rows
            for v in (r.gram, r.rhs, r.weights, r.P, np.array([r.count, r.samples]))
        )
        state = digest(
            v for r in rows for v in (r.hidden, np.array([r.score, r.alarms]))
        )
        yield (
            t,
            index(p),
            int(load),
            step,
            length,
            *centres,
            *map(encode, seqs),
            sum(r.count for r in rows),
            sum(r.alarms for r in rows),
            params,
            state,
            int(pre),
            int(hit),
            int(placed),
        )
        if hit or placed:
            break
        p, load = nxt, fat


def layout(args):
    seed, initial = args
    world = Shelf(seed)
    switch = schedule(seed, "novel")[0]
    traces = {}
    for case in CASES:
        raw = list(scene(seed, case, world, False))
        for mode in MODES:
            trace = list(episode(raw, world.pick, world.place, mode, switch, initial))
            traces[case, mode] = trace
            if mode != "velocity" and not mode.endswith("_whole"):
                assert [r[:9] for r in trace[: switch + 1]] == [
                    r[:9] for r in traces["matched", "ar"][: switch + 1]
                ]
            if mode.endswith("_frozen"):
                assert (
                    trace[: switch + 1]
                    == traces[case, mode.split("_")[0]][: switch + 1]
                )
                assert len({r[11] for r in trace[switch:]}) <= 1
    return seed, switch, traces


def summarize(out, episodes):
    groups = {}
    totals = []
    for case, mode in itertools.product(CASES, MODES):
        g = [e for e in episodes if (e["case"], e["mode"]) == (case, mode)]
        assert [r["seed"] for r in g] == list(TEST)
        for key in OUTCOMES:
            groups[case, mode, key] = np.array([e[key] for e in g])
        totals.append(
            dict(
                case=case,
                mode=mode,
                **{
                    k: sum(r[k] for r in g)
                    for k in (
                        *OUTCOMES,
                        "eligible",
                        "postfits",
                        "postalarms",
                        "prediction_diff",
                        "action_diff",
                    )
                },
            )
        )
    save(out / "summary.csv", totals)
    pairs = (
        [(m, m + "_frozen") for m in PAIRS]
        + [("ar", "cumulative"), ("ar", "velocity")]
        + [(m + "_whole", "velocity") for m in NEW]
    )
    draws = np.random.default_rng(35002).integers(len(TEST), size=(10000, len(TEST)))
    tests = []
    for (m, b), case, k in itertools.product(pairs, CASES, OUTCOMES):
        d = groups[case, m, k] - groups[case, b, k]
        for interaction in range(
            1 + int(k == "placed" and case != "matched" and b.endswith("_frozen"))
        ):
            v = d - interaction * (groups["matched", m, k] - groups["matched", b, k])
            lo, hi = np.percentile(v[draws].mean(axis=1), [2.5, 97.5])
            primary = (
                m in NEW
                and b.endswith("_frozen")
                and k == "placed"
                and case != "matched"
            )
            lower = np.quantile(v[draws].mean(axis=1), 0.05 / 12) if primary else ""
            tests.append(
                {
                    "mode": m,
                    "vs": b,
                    "case": case,
                    "endpoint": k,
                    "interaction": interaction,
                    "mean": v.mean(),
                    "lo": lo,
                    "hi": hi,
                    "positive": sum(v > 0),
                    "negative": sum(v < 0),
                    "primary_lower": lower,
                }
            )
    save(out / "tests.csv", tests)


def run(out):
    assert set(TRAIN).isdisjoint(TEST)
    out.mkdir(parents=True, exist_ok=False)
    initial = prior()
    np.savetxt(out / "readout.csv", initial)
    episodes = []
    with (
        ProcessPoolExecutor(max_workers=4) as pool,
        gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f,
    ):
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["seed", "case", "mode", "switch", *FIELDS])
        for seed, switch, traces in pool.map(layout, [(s, initial) for s in TEST]):
            for (case, mode), g in traces.items():
                writer.writerows((seed, case, mode, switch, *r) for r in g)
                ref = traces[case, mode.removesuffix("_frozen")]
                hit, placed = g[-1][-2:]
                base = g[min(switch, len(g) - 1)]
                episodes.append(
                    {
                        "seed": seed,
                        "case": case,
                        "mode": mode,
                        "switch": switch,
                        "ticks": len(g),
                        "placed": placed,
                        "hit": hit,
                        "timeout": 1 - placed - hit,
                        "eligible": int(len(g) > switch + 1 and not g[switch + 1][-3]),
                        "postfits": g[-1][9] - base[9],
                        "postalarms": g[-1][10] - base[10],
                        "prediction_diff": int(
                            any(x[7:9] != y[7:9] for x, y in zip(ref, g))
                        ),
                        "action_diff": int(any(x[3] != y[3] for x, y in zip(ref, g))),
                    }
                )
    save(out / "episodes.csv", episodes)
    summarize(out, episodes)
    print((out / "summary.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
