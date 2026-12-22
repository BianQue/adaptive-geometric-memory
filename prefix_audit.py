"""Recompute the V33 endpoints and sham contrasts without invoking the planner."""

import csv
import gzip
import itertools
from pathlib import Path

import numpy as np

ROOT = Path("volume_results/motion_prefix")


def audit():
    with gzip.open(ROOT / "trace.csv.gz", "rt") as f:
        rows = list(csv.DictReader(f))

    def label(r):
        return (int(r["seed"]), r["case"], r["mode"])

    groups = {k: list(g) for k, g in itertools.groupby(rows, label)}
    with (ROOT / "episodes.csv").open() as f:
        episodes = list(csv.DictReader(f))
    assert len(episodes) == len(groups) == len({label(r) for r in episodes}) == 432
    assert sum(map(len, groups.values())) == len(rows)
    values = {}
    for e in episodes:
        s, c, m = label(e)
        g = groups[s, c, m]
        ref = groups[s, c, "continued"]
        sham = groups[s, "matched", "continued"]
        last = int(e["switch"])
        n = len(g)
        assert n == int(e["ticks"]) and 1 <= n <= 100 and 11 <= last <= 30
        for t, r in enumerate(g):
            assert int(r["tick"]) == t and int(r["switch"]) == last
            if t <= last:
                assert (
                    list(r.values())[4:]
                    == list(ref[t].values())[4:]
                    == list(sham[t].values())[4:]
                )
            if m == "frozen" and t > last:
                assert r["fitted"] == g[last]["fitted"]
            if t:
                assert r["pos"] == g[t - 1]["step"]
            if t < n - 1:
                assert r["placed"] == r["hit"] == "0"
        assert int(e["eligible"]) == (n > last + 1 and g[last + 1]["pre"] == "0")
        for field, k in [("prediction", "first_prediction"), ("step", "first_action")]:
            diff = next(
                (i for i in range(min(n, len(ref))) if g[i][field] != ref[i][field]), -1
            )
            assert int(e[k]) == diff and (diff < 0 or diff > last)
        for k in ["placed", "hit"]:
            assert g[-1][k] == e[k]
        assert int(e["timeout"]) == 1 - int(e["hit"]) - int(e["placed"])
        assert n == 100 or e["timeout"] == "0"
        for k in ["placed", "hit", "timeout"]:
            values[s, c, m, k] = int(e[k])
    with (ROOT / "summary.csv").open() as f:
        summary = list(csv.DictReader(f))
    assert len(summary) == len({(r["case"], r["mode"]) for r in summary}) == 9
    for r in summary:
        a = [e for e in episodes if e["case"] == r["case"] and e["mode"] == r["mode"]]
        assert len(a) == 48
        for k in ["placed", "hit", "timeout"]:
            assert int(r[k]) == sum(int(e[k]) for e in a)
        assert int(r["at_risk"]) == sum(int(e["eligible"]) for e in a)
        for k in ["prediction", "action"]:
            assert int(r[k + "_diff"]) == sum(int(e["first_" + k]) >= 0 for e in a)
    boot = np.random.default_rng(331007).integers(48, size=(10000, 48))
    with (ROOT / "tests.csv").open() as f:
        tests = list(csv.DictReader(f))
    assert len(tests) == len({tuple(list(r.values())[:4]) for r in tests}) == 22
    for r in tests:
        c, k, m = r["case"], r["endpoint"], r["vs"]

        def effect(case, endpoint=k, control=m):
            return np.array(
                [
                    values[s, case, "continued", endpoint]
                    - values[s, case, control, endpoint]
                    for s in range(44000, 44048)
                ]
            )

        v = effect(c) - int(r["interaction"]) * effect("matched")
        lo, hi = np.quantile(v[boot].sum(1) / 48, [0.025, 0.975])
        assert (v.mean(), lo, hi) == tuple(float(r[x]) for x in ["mean", "lo", "hi"])
        assert (sum(v > 0), sum(v < 0)) == (int(r["positive"]), int(r["negative"]))
    print("V33: verified", len(rows), "ticks, 432 episodes, 22 contrasts")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit()
