import csv
import random
import sys
import time
from pathlib import Path

import numpy as np

from planner_run import save
from volume import INV, SLOPE, START, UNIQUE, Geometry
from volume_repair import GROUPS, MODES, inputs
from volume_roi import ask_dense

FANS = {str(i): np.unique(INV[SLOPE[:, 0] == i]) for i in [-5, 0, 5]}
FANS["all"] = np.arange(len(UNIQUE))


class Fan(Geometry):
    def __init__(self, m, ids):
        super().__init__(m)
        self.base = self.base[ids].copy()
        self.points = self.base.copy()
        self.output = np.empty(len(ids), np.uint8)


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    rng = random.Random(43219)
    manifest = []
    rows = []
    for c in ["Bonn", "UW"]:
        for site in GROUPS[c]:
            for i, pair in enumerate(inputs(c, site, manifest)):
                a, b = [v for _, v in pair]
                gold = ask_dense(b, START)
                order = [(m, h) for m in MODES for h in FANS]
                for rep in range(6):
                    rng.shuffle(order)
                    for m, h in order:
                        ids = FANS[h]
                        g = Fan(m, ids)
                        g.query(START, a)
                        start = time.perf_counter_ns()
                        d, n = g.query(START, b)
                        ns = time.perf_counter_ns() - start
                        assert np.array_equal(d, gold[ids])
                        if rep:
                            rows.append(
                                {
                                    "group": c,
                                    "site": site,
                                    "i": i,
                                    "mode": m,
                                    "fan": h,
                                    "rep": rep,
                                    "ns": ns,
                                    "planes": n,
                                }
                            )
        print(c, len(rows), flush=True)
    save(out / "frames.csv", manifest)
    save(out / "runs.csv", rows)
    summary(out, out)


def summary(src, out):
    repair = Path("volume_results/repair")
    assert (src / "frames.csv").read_bytes() == (repair / "frames.csv").read_bytes()
    original = {}
    for name in ["frames", "uw_frames", "repeat"]:
        with Path("workload_results", name + ".csv").open() as f:
            for r in csv.DictReader(f):
                original[r["scene"], r["path"]] = r["sha256"]
    with (src / "frames.csv").open() as f:
        for r in csv.DictReader(f):
            assert original.pop((r["site"], r["name"])) == r["sha256"]
    assert not original
    with (repair / "runs.csv").open() as f:
        counts = {
            (r["site"], int(r["i"]), r["mode"]): int(r["planes"])
            for r in csv.DictReader(f)
            if r["group"] in ("Bonn", "UW") and r["rep"] == "1"
        }
    data = {}
    with (src / "runs.csv").open() as f:
        for r in csv.DictReader(f):
            key = r["group"], r["site"], int(r["i"]), r["mode"], r["fan"], int(r["rep"])
            assert key not in data and int(r["ns"]) > 0
            data[key] = int(r["ns"]), int(r["planes"])
    totals = []
    for c in ["Bonn", "UW"]:
        for h, ids in FANS.items():
            row = {"group": c, "fan": h, "samples": len(ids)}
            for m in MODES:
                series = []
                for site in GROUPS[c]:
                    for i in range(16):
                        a = np.array(
                            [data.pop((c, site, i, m, h, p)) for p in range(1, 6)]
                        )
                        assert np.all(a[:, 1] == a[0, 1])
                        if h == "all" or m != "roi":
                            assert counts[site, i, m] == a[0, 1]
                        series.append([np.median(a[:, 0]), a[0, 1]])
                row[m] = np.mean(series, axis=0)[0] / 1000
                row[m + "_planes"] = int(np.sum(series, axis=0)[1])
            totals.append(row)
    assert not data
    save(out / "summary.csv", totals)
    print((out / "summary.csv").read_text(), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    run(Path(sys.argv[1]))
