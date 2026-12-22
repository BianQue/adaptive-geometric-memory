import csv
import gzip
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from planner_run import save
from volume_bridge import Challenge
from volume_dynamics import run_episode, scene


class Transition(Challenge):
    def __init__(self, stride, phase, policy):
        super().__init__(stride, phase, 4)
        self.policy = policy
        self.tags = []
        self.locations = []

    def observe(self, t, pos, obs):
        self.locations.append(int(pos[0]))
        self.tags.append((1 if pos[1] >= 24 else 46) if t in self.trigger else 0)
        if self.policy == "drop":
            self.gold, _ = self.clean.query(pos, obs)
        else:
            super().observe(t, pos, obs)

    def deliver(self, t, d, n):
        miss = super().deliver(t, d, n)
        return t in self.trigger if self.policy == "drop" else miss


def summarize(src, out):
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        groups = {}
        for row in csv.DictReader(f):
            key = (int(row["seed"]), row["case"], row["mode"])
            groups.setdefault(key, []).append(
                {k: int(v) for k, v in row.items() if k not in ("case", "mode", "seed")}
            )
    rng = np.random.default_rng(31882)
    trials = []
    for seed in range(8800, 8992):
        phase = int(rng.integers(60))
        for case, stride in [("intact", 0), ("burst", 1), ("spaced", 10)]:
            triggers = (
                set()
                if not stride
                else {1 + (phase + j * stride) % 60 for j in range(6)}
            )
            for mode in ["cache"] if not stride else ["cache", "roi", "drop"]:
                rows = groups.pop((seed, case, mode))
                assert len(rows) <= 95
                errors = 0
                switch = 0
                off = 0
                hits = 0
                late = 0
                for i, r in enumerate(rows):
                    assert (
                        r["t"] == i
                        and r["phase"] == phase
                        and r["tag"]
                        == ((1 if r["y"] >= 24 else 46) if i in triggers else 0)
                    )
                    assert not (i + 1 < len(rows) and (r["goal"] or r["contact"]))
                    if i:
                        assert abs(r["x"] - rows[i - 1]["x"]) <= 1
                        change = r["tag"] != rows[i - 1]["tag"]
                        switch += change
                        if mode == "cache":
                            errors += int(
                                not (r["built"] >= 20 if change else r["built"] <= 3)
                            )
                    assert r["late"] == int(
                        i in triggers if mode == "drop" else bool(i and r["built"] > 4)
                    )
                    hits += i in triggers
                    late += r["late"]
                    off += r["late"] and i not in triggers
                trials.append(
                    {
                        "seed": seed,
                        "case": case,
                        "mode": mode,
                        "ticks": len(rows),
                        "applied": hits,
                        "switches": switch,
                        "late": late,
                        "off": off,
                        "errors": errors,
                        "contact": rows[-1]["contact"],
                        "goal": rows[-1]["goal"],
                    }
                )
    assert not groups
    save(out / "trials.csv", trials)
    cols = ["ticks", "applied", "switches", "late", "off", "errors", "contact", "goal"]
    totals = []
    data = {}
    for case, mode in dict.fromkeys((r["case"], r["mode"]) for r in trials):
        g = [r for r in trials if (r["case"], r["mode"]) == (case, mode)]
        totals.append(
            {"case": case, "mode": mode, **{k: sum(r[k] for r in g) for k in cols}}
        )
        data[case, mode] = np.array([r["contact"] for r in g])
    save(out / "summary.csv", totals)
    boot = np.random.default_rng(742).integers(0, 192, (10000, 192))
    stats = []
    for name, delta in [
        ("spaced-burst", data["spaced", "cache"] - data["burst", "cache"]),
        ("spaced-full-roi", data["spaced", "cache"] - data["spaced", "roi"]),
        ("direct-burst-spaced", data["burst", "drop"] - data["spaced", "drop"]),
        ("roi-spaced-burst", data["spaced", "roi"] - data["burst", "roi"]),
    ]:
        lo, hi = np.percentile(delta[boot].mean(1), [2.5, 97.5])
        pos = int((delta > 0).sum())
        neg = int((delta < 0).sum())
        stats.append(
            {
                "contrast": name,
                "mean": delta.mean(),
                "lo": lo,
                "hi": hi,
                "positive": pos,
                "negative": neg,
                "p": binomtest(pos, pos + neg).pvalue if pos + neg else 1,
            }
        )
    save(out / "tests.csv", stats)
    print((out / "summary.csv").read_text(), (out / "tests.csv").read_text())


def run(out):
    if not __debug__:
        raise RuntimeError("enable assertions")
    out.mkdir(exist_ok=False, parents=True)
    model = scene()
    rng = np.random.default_rng(31882)
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=4) as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            ["seed", "phase", "case", "mode", "t", "x", "y", "z", "tag", "built", "late", "contact", "goal"]
        )
        for seed in range(8800, 8992):
            phase = int(rng.integers(60))
            for case, stride in [("intact", 0), ("burst", 1), ("spaced", 10)]:
                for mode in ["cache"] if not stride else ["cache", "roi", "drop"]:
                    c = Transition(stride, phase, mode)
                    trace = run_episode(
                        model,
                        seed,
                        "cache" if mode == "drop" else mode,
                        0,
                        "coast",
                        intervention=c,
                    )
                    for r, tag in zip(trace, c.tags, strict=True):
                        writer.writerow(
                            [
                                seed,
                                phase,
                                case,
                                mode,
                                *r[:4],
                                tag,
                                r[12],
                                r[10],
                                r[19],
                                r[20],
                            ]
                        )
    summarize(out, out)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
