import csv
from pathlib import Path

import numpy as np

from robot_analysis import SEED, interval, write


def curves(out, hsr=False):
    old = {}
    with Path("expanded/summary.csv").open() as f:
        for r in csv.DictReader(f):
            if r["method"] in ("point10", "zeros"):
                old[r["corpus"], r["split"], r["method"]] = float(r["family_mean"])
    fit = np.array(
        [
            np.mean(
                [old[c, law, "zeros"] - old[c, law, "point10"] for c in ("eth", "MB")]
            )
            for law in ("far", "near")
        ]
    )
    p = np.arange(101) / 100
    switches = (fit[0] * (1 - p) + fit[1] * p) < 0
    with (out / ("hsr_integral.csv" if hsr else "reach_integral.csv")).open() as f:
        records = list(csv.DictReader(f))
    rows = []
    details = []
    for work in sorted(set(r["workload"] for r in records)):
        data = [r for r in records if r["workload"] == work]
        groups = sorted(set(r["group"] for r in data))
        n = len(groups)
        delta = np.array(
            [
                [
                    np.mean(
                        [
                            float(r["zeros"]) - float(r["point10"])
                            for r in data
                            if r["group"] == g and r["law"] == law
                        ]
                    )
                    for law in ("far", "near")
                ]
                for g in groups
            ]
        )
        test = delta[:, 0, None] * (1 - p) + delta[:, 1, None] * p
        paired = test.mean(0)
        observed = paired * switches
        for i in range(len(p)):
            details.append(
                dict(
                    workload=work,
                    near=p[i],
                    predicted=fit[0] * (1 - p[i]) + fit[1] * p[i],
                    use_zeros=int(switches[i]),
                    observed=paired[i],
                    regret=observed[i] - min(0, paired[i]),
                )
            )
        draws = np.random.default_rng(SEED).integers(n, size=(10000, n))
        for policy, v in [
            ("source", switches),
            ("zeros", np.ones_like(p)),
            ("point10", np.zeros_like(p)),
        ]:
            cost = (test * v).mean(1)
            lo, hi = interval(cost[draws].mean(1))
            rows.append(
                dict(
                    workload=work,
                    policy=policy,
                    groups=n,
                    mean_vs_point10=cost.mean(),
                    low=lo,
                    high=hi,
                    mean_regret=cost.mean() - np.minimum(paired, 0).mean(),
                    wrong=int(np.sum((v != (paired < 0)) & (paired != 0))),
                )
            )
    prefix = "hsr_" if hsr else ""
    write(out / (prefix + "choice.csv"), rows)
    write(out / (prefix + "choice_curve.csv"), details)
    print(fit, rows)


if __name__ == "__main__":
    curves(Path("robot_results"))
