"""V41: scale and common support in paired pursuit trials."""

import sys
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from v37 import save


def analyse(path, out):
    a = np.genfromtxt(path, names=True, delimiter=",", encoding="utf8", dtype=None)
    stats, matches, pairs = [], [], []
    for family in np.unique(a["family"]):
        trials = a[a["family"] == family]
        seed = np.unique(trials["seed"])
        ids = np.random.default_rng(410129).integers(len(seed), size=(10000, len(seed)))
        for case in ("sham", "slow", "fast"):
            group = np.sort(trials[trials["case"] == case], order="seed")
            assert np.array_equal(group["seed"], seed)
            f = group["frozen_mm"]
            y = group["continued_mm"]
            d = f - y
            assert np.all(f > 0) and np.isfinite(y).all()
            pct = 100 * d.mean() / f.mean()
            pboot = 100 * d[ids].mean(1) / f[ids].mean(1)
            if case == "sham":
                fs, ds, ps, bs = f, d, pct, pboot
            for mode in ["direct"] if case == "sham" else ["direct", "interaction"]:
                direct = mode == "direct"
                g = d if direct else d - ds
                rel = pct if direct else pct - ps
                rb = pboot if direct else pboot - bs
                boot = g[ids].mean(1)
                lo, hi = np.quantile(boot, [0.025, 0.975])
                l, h = np.quantile(rb, [0.025, 0.975])
                std = g.std(ddof=1)
                stats.append(
                    {
                        "family": family,
                        "case": case,
                        "contrast": mode,
                        "n": len(g),
                        "frozen": f.mean(),
                        "continued": y.mean(),
                        "mm": g.mean(),
                        "lo": lo,
                        "hi": hi,
                        "dz": g.mean() / std if std else "",
                        "relative_pp": rel,
                        "rel_lo": l,
                        "rel_hi": h,
                        "mean_individual_pp": 100
                        * np.mean(d / f if direct else d / f - ds / fs),
                        "lower4": np.quantile(boot, 0.05 / 4),
                        "lower_rel4": np.quantile(rb, 0.05 / 4),
                    }
                )
            if case == "sham":
                continue
            cost = abs(f[:, None] - fs[None, :])
            i, j = linear_sum_assignment(np.where(cost <= 10, cost, len(f) * 11.0))
            good = cost[i, j] <= 10
            i, j = i[good], j[good]
            for a1, b1 in zip(i, j):
                pairs.append(
                    {
                        "family": family,
                        "case": case,
                        "shift_seed": seed[a1],
                        "sham_seed": seed[b1],
                        "frozen_shift": f[a1],
                        "frozen_sham": fs[b1],
                        "delta": d[a1] - ds[b1],
                    }
                )
            matches.append(
                {
                    "family": family,
                    "case": case,
                    "matched": len(i),
                    "excluded_each": len(f) - len(i),
                    "frozen_shift": f[i].mean() if len(i) else "",
                    "frozen_sham": fs[j].mean() if len(i) else "",
                    "mean_gap": cost[i, j].mean() if len(i) else "",
                    "max_gap": cost[i, j].max() if len(i) else "",
                    "delta": (d[i] - ds[j]).mean() if len(i) else "",
                }
            )
    out.mkdir(parents=True, exist_ok=False)
    for name, rows in [("effects", stats), ("support", matches), ("pairs", pairs)]:
        if rows:
            save(out / (name + ".csv"), rows)
    for s in stats + matches:
        if s["family"] == "reservoir":
            print(
                {
                    k: round(float(v), 3) if isinstance(v, np.floating) else v
                    for k, v in s.items()
                }
            )


if __name__ == "__main__":
    analyse(Path(sys.argv[1]), Path(sys.argv[2]))
