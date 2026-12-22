import csv
import hashlib
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from planner_run import save
from volume import Geometry
from volume_dynamics import run_episode, scene


class Challenge:
    def __init__(self, schedule, phase, cap):
        self.trigger = (
            set()
            if not schedule
            else {1 + (phase + j * schedule) % 60 for j in range(6)}
        )
        self.cap = cap
        self.clean = Geometry("rebuild")
        self.applied = 0

    def observe(self, t, pos, obs):
        self.gold, _ = self.clean.query(pos, obs)
        if t in self.trigger:
            self.applied += 1
            obs[:, 1 if pos[1] >= 24 else 46, 18] ^= True

    def deliver(self, t, d, n):
        assert np.array_equal(d, self.gold)
        return bool(t and n > self.cap)


def run(out):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    out.mkdir(exist_ok=False, parents=True)
    rng = np.random.default_rng(32012)
    model = scene()
    results = []
    for s in range(7300, 7396):
        phase = int(rng.integers(60))
        reference = None
        for kind, stride in [("clean", 0), ("burst", 1), ("spaced", 10)]:
            for mode in ["cache", "roi"]:
                for cap in (4, 23):
                    c = Challenge(stride, phase, cap)
                    trace = run_episode(model, s, mode, 0, "coast", intervention=c)
                    states = np.array([r[:11] + r[13:21] for r in trace], dtype="<f8")
                    sig = hashlib.sha256(states.tobytes()).hexdigest()
                    if reference is None:
                        reference = sig
                    if cap == 23 or not stride:
                        assert sig == reference
                    miss = [int(r[10]) for r in trace]
                    results.append(
                        {
                            "seed": s,
                            "phase": phase,
                            "case": kind,
                            "mode": mode,
                            "cap": cap,
                            "ticks": len(trace),
                            "edits": c.applied,
                            "miss": sum(miss),
                            "off_trigger": sum(
                                a for i, a in enumerate(miss) if i not in c.trigger
                            ),
                            "max_run": max(
                                map(len, "".join(map(str, miss)).split("0"))
                            ),
                            "builds": sum(r[12] for r in trace),
                            "contact": trace[-1][19],
                            "goal": trace[-1][20],
                            "same": int(sig == reference),
                            "sha256": sig,
                        }
                    )
    save(out / "trial.csv", results)
    summarize(out / "trial.csv", out)


def summarize(path, out):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    assert (
        len(rows)
        == len({(r["seed"], r["case"], r["mode"], r["cap"]) for r in rows})
        == 1152
    )
    boot = np.random.default_rng(134).integers(0, 96, (10000, 96))
    results = []
    tests = []
    for cap in (4, 23):
        for kind in ["clean", "burst", "spaced"]:
            for m in ["cache", "roi"]:
                g = [
                    r
                    for r in rows
                    if r["case"] == kind and r["mode"] == m and int(r["cap"]) == cap
                ]
                assert [int(r["seed"]) for r in g] == list(range(7300, 7396))
                d = {"case": kind, "cap": cap, "mode": m}
                for k in [
                    "ticks",
                    "edits",
                    "miss",
                    "off_trigger",
                    "builds",
                    "contact",
                    "goal",
                    "same",
                ]:
                    d[k] = sum(int(r[k]) for r in g)
                d["mean_longest"] = np.mean([int(r["max_run"]) for r in g])
                results.append(d)
                v = np.array([int(r["contact"]) for r in g])
                if m == "cache":
                    base = v
                else:
                    z = base - v
                    lo, hi = np.percentile(z[boot].mean(1), [2.5, 97.5])
                    n = int((z != 0).sum())
                    w = int((z > 0).sum())
                    tests.append(
                        {
                            "case": kind,
                            "cap": cap,
                            "diff": z.mean(),
                            "lo": lo,
                            "hi": hi,
                            "positive": w,
                            "negative": n - w,
                            "p": binomtest(w, n).pvalue if n else 1,
                        }
                    )
    save(out / "summary.csv", results)
    save(out / "tests.csv", tests)
    print(
        (out / "summary.csv").read_text(), (out / "tests.csv").read_text(), flush=True
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
