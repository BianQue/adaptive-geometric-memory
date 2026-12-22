"""V33. Intervene on fitting after the common prefix; never withhold observations."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from motion_learn import episode
from planner_run import save
from volume_gantry import Shelf
from volume_unseen import scene, schedule

CASES = ("matched", "novel", "reversed")
MODES = ("continued", "frozen", "cumulative")
ENDPOINTS = ("placed", "hit", "timeout")


def first(a, b, i):
    return next(
        (t for t, (x, y) in enumerate(zip(a, b, strict=False)) if x[i] != y[i]), -1
    )


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    with gzip.open(out / "trace.csv.gz", "wt", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "seed",
                "case",
                "mode",
                "switch",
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
        for seed in range(44000, 44048):
            world = Shelf(seed)
            switch = schedule(seed, "novel")[0]
            for case in CASES:
                raw = list(scene(seed, case, world, False))
                check = list(scene(seed, case, world, True))
                assert np.array_equal(raw, check)
                runs = {}
                for m in MODES:
                    args = {"intervention": (switch, m)}
                    g = list(episode(raw, world.pick, world.place, "ar", **args))
                    assert g == list(
                        episode(check, world.pick, world.place, "ar", True, **args)
                    )
                    runs[m] = g
                    w.writerows([seed, case, m, switch, *r] for r in g)
                    ref = runs["continued"]
                    assert ref[: switch + 1] == g[: switch + 1]
                    if m == "frozen":
                        assert len({r[6] for r in g[switch:]}) <= 1
                    a = first(ref, g, 3)
                    d = first(ref, g, 5)
                    assert a < 0 or switch < d <= a
                    assert a >= 0 or len(g) == len(ref)
                    hit, placed = g[-1][-2:]
                    rows.append(
                        {
                            "seed": seed,
                            "case": case,
                            "mode": m,
                            "switch": switch,
                            "ticks": len(g),
                            "eligible": int(
                                len(g) > switch + 1 and not g[switch + 1][7]
                            ),
                            "first_prediction": d,
                            "first_action": a,
                            "hit": hit,
                            "placed": placed,
                            "timeout": 1 - hit - placed,
                        }
                    )
                if case == "matched":
                    prefix = runs["continued"][: switch + 1]
                else:
                    assert prefix == runs["continued"][: switch + 1]
    save(out / "episodes.csv", rows)
    totals = []
    x = {}
    for c, m in itertools.product(CASES, MODES):
        group = [r for r in rows if r["case"] == c and r["mode"] == m]
        assert [r["seed"] for r in group] == list(range(44000, 44048))
        for k in ENDPOINTS:
            x[c, m, k] = np.array([r[k] for r in group])
        totals.append(
            {
                "case": c,
                "mode": m,
                **{k: sum(x[c, m, k]) for k in ENDPOINTS},
                "at_risk": sum(r["eligible"] for r in group),
                "prediction_diff": sum(r["first_prediction"] >= 0 for r in group),
                "action_diff": sum(r["first_action"] >= 0 for r in group),
            }
        )
    save(out / "summary.csv", totals)
    tests = []
    boot = np.random.default_rng(331007).integers(48, size=(10000, 48))
    for c, m, k in itertools.product(CASES, MODES[1:], ENDPOINTS):
        delta = x[c, "continued", k] - x[c, m, k]
        for interaction in range(1 + int(c != "matched" and k == "placed")):
            v = delta - interaction * (
                x["matched", "continued", k] - x["matched", m, k]
            )
            lo, hi = np.percentile(v[boot].mean(1), [2.5, 97.5])
            tests.append(
                {
                    "case": c,
                    "vs": m,
                    "endpoint": k,
                    "interaction": interaction,
                    "mean": v.mean(),
                    "lo": lo,
                    "hi": hi,
                    "positive": (v > 0).sum(),
                    "negative": (v < 0).sum(),
                }
            )
    save(out / "tests.csv", tests)
    print((out / "summary.csv").read_text(), (out / "tests.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
