import csv
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from planner_run import save
from volume_run import FAMILIES, LIMITS, METHODS, NATIVE, SEEDS


def analyze(root, out):
    out.mkdir(exist_ok=True, parents=True)
    with (root / "episodes.csv").open() as f:
        rows = list(csv.DictReader(f))
    expected = {
        (f, i, p, u, m)
        for f in FAMILIES
        for i in SEEDS
        for p in range(1, 6)
        for u in LIMITS
        for m in (METHODS if u == 0 and i < 1002 else NATIVE)
    }
    table = {}
    for r in rows:
        key = r["family"], int(r["seed"]), int(r["rep"]), int(r["us"]), r["mode"]
        assert key in expected
        expected.remove(key)
        table[key] = {k: int(v) for k, v in r.items() if k not in ("family", "mode")}
    assert not expected
    sums = []
    tests = []
    rng = np.random.default_rng(7338)
    for f in FAMILIES:
        for u in LIMITS:
            metrics = {}
            for m in METHODS if u == 0 else NATIVE:
                seeds = SEEDS if m in NATIVE else range(1000, 1002)
                a = {
                    k: np.array(
                        [[table[f, i, p, u, m][k] for i in seeds] for p in range(1, 6)]
                    )
                    for k in (
                        "goal",
                        "contact",
                        "ticks",
                        "missed",
                        "init_ns",
                        "geom_ns",
                        "decision_ns",
                        "sense_ns",
                        "builds",
                    )
                }
                t = a["decision_ns"].sum(1) / 1e6
                whole = t + (a["sense_ns"] + a["init_ns"]).sum(1) / 1e6
                d = {
                    "family": f,
                    "us": u,
                    "mode": m,
                    "n": a["goal"].size,
                    "complete": a["goal"].sum(),
                    "contact": a["contact"].sum(),
                    "timeout": a["goal"].size - a["goal"].sum() - a["contact"].sum(),
                    "ticks": a["ticks"].sum(),
                    "missed": a["missed"].sum(),
                    "builds": a["builds"].sum(),
                    "median_ms": np.median(t),
                    "min_ms": min(t),
                    "max_ms": max(t),
                    "geometry_ms": np.median(a["geom_ns"].sum(1) / 1e6),
                    "whole_ms": np.median(whole),
                    "whole_min": min(whole),
                    "whole_max": max(whole),
                    "min_goals": min(a["goal"].sum(1)),
                    "max_goals": max(a["goal"].sum(1)),
                }
                sums.append(d)
                metrics[m] = a
                if m in NATIVE:
                    print(
                        f,
                        u,
                        m,
                        *[
                            round(float(d[k]), 3)
                            for k in (
                                "complete",
                                "contact",
                                "missed",
                                "median_ms",
                                "min_ms",
                                "max_ms",
                                "whole_ms",
                                "geometry_ms",
                            )
                        ],
                    )
            for m in ("direct", "rebuild"):
                for k in ["decision_ns"] if not u else ["goal", "contact"]:
                    mult = 1e-6 if k == "decision_ns" else 1
                    z = (metrics["cache"][k] - metrics[m][k]).mean(0) * mult
                    left, right = np.percentile(
                        rng.choice(z, (10000, len(z))).mean(1), [2.5, 97.5]
                    )
                    n = np.count_nonzero(z)
                    pos = (z > 0).sum()
                    pval = binomtest(int(pos), int(n)).pvalue if n else 1
                    tests.append(
                        {
                            "family": f,
                            "us": u,
                            "baseline": m,
                            "metric": "decision_ms" if k == "decision_ns" else k,
                            "mean": z.mean(),
                            "lo": left,
                            "hi": right,
                            "positive": pos,
                            "negative": n - pos,
                            "ties": len(z) - n,
                            "p": pval,
                            "holm": "",
                        }
                    )
    pri = sorted(
        [
            a
            for a in tests
            if a["family"] == "moving"
            and (a["us"], a["metric"]) in [(0, "decision_ms"), (70, "goal")]
        ],
        key=lambda x: x["p"],
    )
    assert len(pri) == 4
    adj = 0
    for i, r in enumerate(pri):
        adj = max(adj, min(1, (4 - i) * r["p"]))
        r["holm"] = adj
        print("primary", r)
    save(out / "summary.csv", sums)
    save(out / "tests.csv", tests)


if __name__ == "__main__":
    analyze(Path(sys.argv[1]), Path(sys.argv[2]))
