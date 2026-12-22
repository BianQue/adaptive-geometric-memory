"""Summarize V50 paired episode data at the level of independent fits."""

import csv
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest
from scipy.stats import t as student

from v37 import save


def summarize(out):
    with (out / "episodes.csv").open() as f:
        rows = list(csv.DictReader(f))
    with np.load(out / "steps.npz") as archive:
        ages = []
        contrasts = {}
        for case in ("sham", "slow", "fast", "half_slow", "half_fast"):
            for arm in ("nearest", "capped"):
                s = archive[case + "_" + arm][:, :, -128:]
                lag = np.arange(64, 192) - s
                ages.append(
                    {
                        "case": case,
                        "arm": arm,
                        "queries": s.size,
                        "latest": (lag == 0).sum(),
                        "pre_switch": (s < 64).sum(),
                        "median": np.median(lag),
                        "max": lag.max(),
                    }
                )
            losses = np.array(
                [
                    [float(r[k]) for k in ("nearest", "freeze", "latest", "capped")]
                    for r in rows
                    if r["case"] == case
                ]
            ).reshape(20, 64, 4)
            near, frozen, latest, cap = losses.transpose(2, 0, 1)
            for key, values in [
                ("G", latest - near),
                ("F", frozen - near),
                ("C", latest - cap),
            ]:
                contrasts[key + "_" + case] = values.mean(axis=1)
            if case != "sham":
                d = contrasts["G_" + case] - contrasts["G_sham"]
                contrasts["D_" + case] = d
                contrasts["H_" + case] = (
                    contrasts["C_" + case] - contrasts["C_sham"] - d
                )
    directions = {"G_sham": 1}
    for case in ("slow", "fast"):
        contrasts["dose_" + case] = contrasts["D_" + case] - contrasts["D_half_" + case]
        for k in ("G_", "D_", "D_half_", "dose_", "F_", "H_"):
            directions[k + case] = 1 if k in ("F_", "H_") else -1
    blocks = [
        dict(block=b, **{k: v[b] for k, v in contrasts.items()}) for b in range(20)
    ]
    stats = []
    for k, v in contrasts.items():
        margin = student.ppf(0.975, 19) * v.std(ddof=1) / np.sqrt(20)
        r = {
            "contrast": k,
            "mean": v.mean(),
            "lo": v.mean() - margin,
            "hi": v.mean() + margin,
            "minimum": v.min(),
            "maximum": v.max(),
            "positive": (v > 0).sum(),
            "negative": (v < 0).sum(),
            "direction": "",
            "p": "",
            "adjusted": "",
            "passed": "",
        }
        if k in directions:
            sign = directions[k]
            p = binomtest(
                int((sign * v > 0).sum()), 20, 0.5, alternative="greater"
            ).pvalue
            r.update(
                direction=sign, p=p, adjusted=min(1, 13 * p), passed=int(13 * p <= 0.05)
            )
        stats.append(r)
    save(out / "ages.csv", ages)
    save(out / "blocks.csv", blocks)
    save(out / "tests.csv", stats)


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
