"""Separate byte-level reconstruction of the cached occupancy and transaction frontier."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume import Tunnel


def check(src, out):
    groups = {}
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        for key, rows in itertools.groupby(
            csv.DictReader(f),
            lambda r: (int(r["seed"]), r["case"], r["mode"], int(r["discard"])),
        ):
            seed, case, mode, discard = key
            cache = {}
            w = Tunnel(seed, "moving")
            crossed = False
            seen = False
            frontier = 0
            acc = groups.setdefault(
                key[1:],
                {
                    "case": case,
                    "mode": mode,
                    "discard": discard,
                    "runs": 0,
                    "ticks": 0,
                    "locked": 0,
                    "locked_ticks": 0,
                    "locked_contacts": 0,
                    "post_trigger_lock": 0,
                    "max_lag": 0,
                    "end_late_unlocked": 0,
                },
            )
            acc["runs"] += 1
            for t, r in enumerate(rows):
                x, y = int(r["x"]), int(r["y"])
                phase = int(r["phase"])
                stride = {"intact": 0, "burst": 1, "spaced": 10}[case]
                pulse = bool(
                    stride and t in {1 + (phase + j * stride) % 60 for j in range(6)}
                )
                a = w.step(t)[x - 4 : x + 19].copy()
                if pulse:
                    a[:, 1 if y >= 24 else 46, 18] ^= True
                lo, hi = (
                    (0, 48) if mode == "cache" else (max(0, y - 18), min(48, y + 19))
                )
                edits = {
                    j: v
                    for j, v in enumerate(a, x - 4)
                    if j not in cache or not np.array_equal(v[lo:hi], cache[j][lo:hi])
                }
                miss = int(t > 0 and len(edits) > 4)
                assert len(edits) == int(r["built"]) and miss == int(r["late"])
                if t:
                    lag = x - frontier
                    acc["max_lag"] = max(acc["max_lag"], lag)
                    if lag >= 5:
                        assert discard and miss
                        crossed = True
                    if crossed:
                        assert miss and lag >= 5
                        acc["locked_ticks"] += 1
                        seen |= not pulse
                if not miss or not discard:
                    cache.update(edits)
                    frontier = x
                acc["ticks"] += 1
            acc["locked"] += int(crossed)
            acc["locked_contacts"] += int(crossed) * int(r["contact"])
            acc["post_trigger_lock"] += int(seen)
            acc["end_late_unlocked"] += int(not crossed and miss)
    assert len(groups) == 12 and all(x["runs"] == 128 for x in groups.values())
    save(out / "frontier.csv", list(groups.values()))
    print((out / "frontier.csv").read_text())


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:3]))
