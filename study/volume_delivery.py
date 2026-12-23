import csv
import gzip
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from planner_run import save
from volume_dynamics import run_episode, scene


def swap(model, source, out):
    evidence = []
    with (
        (source / "episodes.csv").open() as f,
        gzip.open(source / "steps.csv.gz", "rt") as log,
    ):
        it = csv.reader(log)
        next(it)
        for ep in csv.DictReader(f):
            s, p, u, fb, m = list(ep.values())[:5]
            a = [next(it) for _ in range(int(ep["ticks"]))]
            assert all(x[:5] == [s, p, u, fb, m] for x in a)
            other = "cache" if m == "rebuild" else "rebuild"
            b = run_episode(model, int(s), other, int(u), fb, [int(x[15]) for x in a])
            assert len(a) == len(b)
            worst = 0.0
            for x, y in zip(a, b, strict=True):
                assert (
                    list(map(int, x[5:16])) == y[:11]
                    and list(map(int, x[24:26])) == y[19:21]
                    and x[26] == y[21]
                )
                worst = max(
                    worst, float(np.max(np.abs(np.array(x[18:24], float) - y[13:19])))
                )
            assert worst < 1e-10
            evidence.append(
                {
                    "seed": s,
                    "rep": p,
                    "us": u,
                    "fallback": fb,
                    "donor": m,
                    "recipient": other,
                    "ticks": len(a),
                    "worst": worst,
                }
            )
        assert next(it, None) is None
    assert len(evidence) == 1440
    save(out / "swap.csv", evidence)
    print(
        "swap",
        len(evidence),
        sum(x["ticks"] for x in evidence),
        max(x["worst"] for x in evidence),
        flush=True,
    )


def spacing(model, out):
    rng = np.random.default_rng(34059)
    rows = []
    for seed in range(4200, 4296):
        phase = int(rng.integers(60))
        for label, step in [("none", 0), ("burst", 1), ("spaced", 10)]:
            mask = np.zeros(95, bool)
            if step:
                mask[1 + (phase + step * np.arange(6)) % 60] = True
            for fb in ("brake", "coast") if step else ("brake",):
                r = run_episode(model, seed, "cache", 0, fb, mask.tolist())
                rows.append(
                    {
                        "seed": seed,
                        "phase": phase,
                        "schedule": label,
                        "fallback": fb,
                        "ticks": len(r),
                        "delivered_misses": sum(x[10] for x in r),
                        "contact": r[-1][19],
                        "goal": r[-1][20],
                        "x": r[-1][13],
                    }
                )
    save(out / "spacing.csv", rows)
    boot = np.random.default_rng(9201).integers(0, 96, (10000, 96))
    stats = []

    def series(k, f, l):
        return np.array(
            [r[k] for r in rows if r["fallback"] == f and r["schedule"] == l]
        )

    for k in ("contact", "goal"):
        diff = {}
        for f in ("brake", "coast"):
            a = series(k, f, "burst")
            b = series(k, f, "spaced")
            d = a - b
            diff[f] = d
            n = int((d != 0).sum())
            w = int((d > 0).sum())
            lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
            stats.append(
                {
                    "metric": k,
                    "fallback": f,
                    "burst": a.sum(),
                    "spaced": b.sum(),
                    "diff": d.mean(),
                    "lo": lo,
                    "hi": hi,
                    "positive": w,
                    "negative": n - w,
                    "p": binomtest(w, n).pvalue if n else 1,
                }
            )
        z = diff["coast"] - diff["brake"]
        lo, hi = np.percentile(z[boot].mean(1), [2.5, 97.5])
        stats.append(
            {
                "metric": k,
                "fallback": "interaction",
                "diff": z.mean(),
                "lo": lo,
                "hi": hi,
            }
        )
    save(out / "spacing_stats.csv", stats)
    print((out / "spacing_stats.csv").read_text(), flush=True)
    for f in ("brake", "coast"):
        for label in ("none", "burst", "spaced"):
            v = series("delivered_misses", f, label)
            if len(v):
                print(
                    f,
                    label,
                    "goal/contact/ticks/misses/full",
                    *(
                        series(k, f, label).sum()
                        for k in ["goal", "contact", "ticks", "delivered_misses"]
                    ),
                    int((v == 6).sum()),
                    flush=True,
                )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    target = Path(sys.argv[1])
    target.mkdir(exist_ok=False, parents=True)
    model = scene()
    spacing(model, target)
    swap(model, Path("volume_results/dynamics"), target)
