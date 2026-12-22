"""Post-review diagnostics. Distinguish a service premise from a contact outcome."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

from planner_run import save

ROOT = Path("volume_results")


def check(out):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with gzip.open(ROOT / "camera/trace.csv.gz", "rt") as f:
        for key, group in itertools.groupby(
            csv.DictReader(f), lambda r: (int(r["n"]), int(r["seed"]), r["mode"])
        ):
            n, seed, m = key
            if m not in ("front", "front2"):
                continue
            previous = 0
            streak = longest = bad = maximum = 0
            for t, r in enumerate(group):
                assert int(r["tick"]) == t
                d, b, l = (int(r[k]) for k in ("dirty", "built", "late"))
                assert b == (min(d, 4) if t else 23) and l == int(t > 0 and d > 4)
                if t:
                    excess = d - previous
                    maximum = max(maximum, excess)
                    bad += int(excess > 3)
                previous = d - b
                streak = streak + 1 if l else 0
                longest = max(longest, streak)
            rows.append(
                {
                    "n": n,
                    "seed": seed,
                    "mode": m,
                    "boundaries": t,
                    "violations": bad,
                    "max_net": maximum,
                    "longest": longest,
                }
            )
    assert len(rows) == len({(r["n"], r["seed"], r["mode"]) for r in rows}) == 256
    save(out / "camera_bounds.csv", rows)
    totals = []
    for n, m in itertools.product((17, 33), ("front", "front2")):
        a = [r for r in rows if r["n"] == n and r["mode"] == m]
        assert {r["seed"] for r in a} == set(range(18000, 18064))
        totals.append(
            {
                "n": n,
                "mode": m,
                **{k: sum(r[k] for r in a) for k in ("boundaries", "violations")},
                **{k: max(r[k] for r in a) for k in ("max_net", "longest")},
            }
        )
    save(out / "bounds.csv", totals)
    print("camera:", totals)
    trajectories = {}
    with gzip.open(ROOT / "versions/trace.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if r["case"] == "spaced" and r["mode"] in ("discard", "front2", "rear2"):
                k = int(r["seed"]), r["mode"]
                a = trajectories.setdefault(k, [])
                assert int(r["tick"]) == len(a)
                a.append(
                    tuple(
                        r[v]
                        for v in (
                            "phase",
                            "tick",
                            "x",
                            "y",
                            "z",
                            "px",
                            "py",
                            "pz",
                            "ax",
                            "ay",
                            "az",
                            "late",
                            "qx",
                            "qy",
                            "qz",
                            "vx",
                            "vy",
                            "vz",
                            "contact",
                            "goal",
                            "digest",
                        )
                    )
                )
    assert len(trajectories) == 384
    audit = []
    for seed in range(16000, 16128):
        a = trajectories[seed, "discard"]
        audit.append(
            {
                "seed": seed,
                "ticks": len(a),
                **{m: int(a == trajectories[seed, m]) for m in ("front2", "rear2")},
            }
        )
    save(out / "spaced.csv", audit)
    print(
        "identical spaced trajectories:",
        sum(r["front2"] for r in audit),
        sum(r["rear2"] for r in audit),
        sum(r["ticks"] for r in audit),
    )
    with gzip.open(ROOT / "empty/trace.csv.gz", "rt") as f:
        a = list(csv.DictReader(f))
    with (ROOT / "empty/episodes.csv").open() as f:
        records = {(r["n"], r["seed"], r["mode"]): r for r in csv.DictReader(f)}
    assert len(records) == 640
    for k, g in itertools.groupby(a, lambda r: (r["n"], r["seed"], r["mode"])):
        r = records.pop(k)
        tick = list(g)
        assert len(tick) == int(r["ticks"]) and [int(t["tick"]) for t in tick] == list(
            range(len(tick))
        )
        assert all(tick[-1][v] == r[v] for v in ("contact", "goal"))
        assert sum(int(t["late"]) for t in tick) == int(r["misses"])
        assert sum(int(t["built"]) for t in tick[1:]) == int(r["units"])
        assert sum(int(t["reuse"]) for t in tick) == int(r["old_empty"]) + int(
            r["old_nonempty"]
        )
        if k[2] != "unlimited":
            assert all(int(t["built"]) <= 4 for t in tick[1:])
    assert not records
    print("verified V15 tick and episode accounting", len(a))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    check(Path(sys.argv[1]))
