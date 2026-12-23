"""Reconstruct V35 decisions and paired statistics using the archived forecasts."""

import csv
import gzip
import itertools
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from volume_delayed import checked_path
from volume_evidence import inflate
from volume_gantry import START, Shelf
from volume_gantry_verify import X, Y, Z, bits, point
from volume_unseen import scene, schedule

SEEDS = range(54000, 54048)
CASES = ("matched", "novel", "reversed")
PAIRED = ("ar", "rls", "segment", "reservoir")
MODES = {m + s for m in PAIRED for s in ("", "_frozen")} | {
    "cumulative",
    "velocity",
    "rls_whole",
    "segment_whole",
    "reservoir_whole",
}
MASKS = {
    (j, format(y, "x")): bits((abs(X - x) <= 2) & (abs(Y - y) <= 4))
    for j, x in enumerate((8, 19))
    for y in range(5, 16)
}
KEEP = bits((X <= 6) | ((X >= 11) & (X <= 16)) | (X >= 22))


def raw_rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def position(i):
    return i // 560, i // 28 % 20, i % 28


def inspect_layout(job):
    seed, traces = job
    assert set(traces) == set(itertools.product(CASES, MODES))
    world = Shelf(seed)
    switch = schedule(seed, "novel")[0]
    sham = list(scene(seed, "matched", world, True))
    baseline = traces["matched", "ar"]
    result = []
    decisions = 0
    for case in CASES:
        frames = list(scene(seed, case, world, True))
        assert all(
            np.array_equal(a, b)
            for a, b in zip(frames, scene(seed, case, world, False), strict=True)
        )
        if case != "matched":
            assert np.array_equal(
                frames[: switch + 1], sham[: switch + 1]
            ) and not np.array_equal(frames, sham)
        for mode in sorted(MODES):
            trace = traces[case, mode]
            ref = traces[case, mode.removesuffix("_frozen")]
            assert 1 <= len(trace) <= 100
            p, loaded = START, False
            prior = [None, None]
            for t, r in enumerate(trace):
                assert int(r["switch"]) == switch and int(r["tick"]) == t
                assert position(int(r["pos"])) == p and int(r["load"]) == loaded
                if t <= switch:
                    assert (
                        list(r.values())[4:]
                        == list(ref[t].values())[4:]
                        == list(traces["matched", mode][t].values())[4:]
                    )
                    if mode != "velocity" and not mode.endswith("_whole"):
                        assert (
                            list(r.values())[4:13] == list(baseline[t].values())[4:13]
                        )
                elif mode.endswith("_frozen"):
                    assert (
                        r["parameters"] == trace[switch]["parameters"]
                        and r["fits"] == trace[switch]["fits"]
                    )
                a = frames[t]
                pre = bool(point(p) & inflate(bits(a), loaded))
                assert int(r["pre"]) == pre
                step = int(r["step"])
                seqs = (r["pred1"], r["pred2"])
                if pre:
                    assert (
                        position(step) == p
                        and int(r["length"]) == 0
                        and seqs == ("-", "-")
                    )
                else:
                    visible = (
                        (abs(X - p[2]) <= 8)
                        & (abs(Y - p[1]) <= 8)
                        & (abs(Z - p[0]) <= 8)
                    )
                    now = bits(visible & a)
                    n = min(60, 100 - t)
                    for j, (x, col) in enumerate(((8, "left"), (19, "right"))):
                        if abs(p[2] - x) <= 8:
                            rows = range(max(0, p[1] - 8), min(20, p[1] + 9))
                            prior[j] = min(
                                (
                                    sum(
                                        (abs(y - c) <= 4) != bool(a[p[0], y, x])
                                        for y in rows
                                    ),
                                    abs(c - (prior[j] or 10)),
                                    c,
                                )
                                for c in range(5, 16)
                            )[2]
                            assert int(r[col]) == prior[j] == int(seqs[j][0], 16)
                        else:
                            assert r[col] == "-"
                        assert seqs[j] == "-" if prior[j] is None else len(seqs[j]) == n
                    masks = [inflate(now, loaded)]
                    for h in range(1, n):
                        b = now & KEEP
                        for j, seq in enumerate(seqs):
                            if seq != "-":
                                b |= MASKS[j, seq[h]]
                        masks.append(inflate(b, loaded))
                    assert (
                        checked_path(
                            p,
                            world.place if loaded else world.pick,
                            masks,
                            int(r["length"]),
                        )
                        == step
                    )
                    decisions += 1
                nxt = position(step)
                fat = loaded or nxt == world.pick
                hit = pre or bool(point(nxt) & inflate(bits(a), fat))
                placed = not hit and loaded and nxt == world.place
                assert (int(r["hit"]), int(r["placed"])) == (hit, placed)
                assert (t + 1 == len(trace)) == (hit or placed or t == 99)
                p, loaded = nxt, fat
            base = trace[min(switch, len(trace) - 1)]

            def changed(keys, ref=ref, trace=trace):
                return int(
                    any(
                        x[k] != y[k]
                        for x, y in zip(ref, trace, strict=False)
                        for k in keys
                    )
                )

            result.append(
                {
                    "seed": seed,
                    "case": case,
                    "mode": mode,
                    "switch": switch,
                    "ticks": len(trace),
                    "placed": int(placed),
                    "hit": int(hit),
                    "timeout": int(not (placed or hit)),
                    "eligible": int(
                        len(trace) > switch + 1 and trace[switch + 1]["pre"] == "0"
                    ),
                    "postfits": int(r["fits"]) - int(base["fits"]),
                    "postalarms": int(r["alarms"]) - int(base["alarms"]),
                    "prediction_diff": changed(("pred1", "pred2")),
                    "action_diff": changed(("step",)),
                }
            )
            if mode == "reservoir_frozen" and result[-1]["eligible"]:
                assert any(row["state"] != base["state"] for row in trace[switch + 1 :])
    return decisions, result


def jobs(reader):
    for seed, rows in itertools.groupby(reader, lambda r: int(r["seed"])):
        traces = {}
        for key, chunk in itertools.groupby(rows, lambda r: (r["case"], r["mode"])):
            assert key not in traces
            traces[key] = list(chunk)
        yield seed, traces


def audit(root):
    episodes = {}
    decisions = 0
    with (
        gzip.open(root / "trace.csv.gz", "rt") as f,
        ProcessPoolExecutor(max_workers=4) as pool,
    ):
        for count, rows in pool.map(inspect_layout, jobs(csv.DictReader(f))):
            decisions += count
            for e in rows:
                key = e["seed"], e["case"], e["mode"]
                assert key not in episodes
                episodes[key] = e
    assert set(episodes) == set(itertools.product(SEEDS, CASES, MODES))
    assert sorted(tuple(map(str, e.values())) for e in episodes.values()) == sorted(
        tuple(e.values()) for e in raw_rows(root / "episodes.csv")
    )
    totals = raw_rows(root / "summary.csv")
    assert len(totals) == len({(r["case"], r["mode"]) for r in totals}) == 39
    for r in totals:
        for k in list(r)[2:]:
            assert int(r[k]) == sum(episodes[s, r["case"], r["mode"]][k] for s in SEEDS)
    draws = np.random.default_rng(35002).integers(48, size=(10000, 48))
    tests = raw_rows(root / "tests.csv")
    assert len(tests) == len({tuple(list(r.values())[:5]) for r in tests}) == 89
    primary = 0
    for r in tests:
        m, b, c, k = r["mode"], r["vs"], r["case"], r["endpoint"]

        def delta(world, model=m, control=b, endpoint=k):
            return np.array(
                [
                    episodes[s, world, model][endpoint]
                    - episodes[s, world, control][endpoint]
                    for s in SEEDS
                ]
            )

        d = delta(c) - int(r["interaction"]) * delta("matched")
        means = d[draws].sum(1) / 48
        assert (float(r["mean"]), float(r["lo"]), float(r["hi"])) == (
            sum(d) / 48,
            *np.quantile(means, [0.025, 0.975]),
        )
        assert (int(r["positive"]), int(r["negative"])) == (
            (d > 0).sum(),
            (d < 0).sum(),
        )
        if m in PAIRED[1:] and b == m + "_frozen" and c != "matched" and k == "placed":
            primary += 1
            assert float(r["primary_lower"]) == np.quantile(means, 0.05 / 12)
        else:
            assert not r["primary_lower"]
    assert primary == 12
    print(
        "Verified",
        len(episodes),
        "episodes,",
        sum(e["ticks"] for e in episodes.values()),
        "ticks,",
        decisions,
        "first actions,",
        len(tests),
        "paired contrasts and",
        primary,
        "adjusted bounds.",
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit(Path(sys.argv[1]))
