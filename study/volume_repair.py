"""V9: sparse repair and unmodified depth transitions."""

import csv
import hashlib
import json
import platform
import random
import sys
import time
from pathlib import Path

import numpy as np

from planner_run import save
from volume import LIB, START, Geometry, choose, distance
from volume_depth import project
from volume_roi import ask_dense, views
from workload_data import DYNAMIC, REPEAT, WASHINGTON, load

MODES = ("cache", "roi", "repair", "rebuild")
GROUPS = {
    "Bonn": DYNAMIC + REPEAT,
    "UW": WASHINGTON,
    **{c: list(map(str, range(6100, 6116))) for c in ["moving", "remote", "storm"]},
}


def repair_check():
    rng = np.random.default_rng(529)
    v = rng.random((23, 48, 36)) < 0.04
    g = Geometry("repair")
    g.query(START, v)
    for y in range(48):
        for band in [1, 1, 8, 48]:
            v[5, y : min(y + band, 48), y % 36] ^= True
            d, n = g.query(START, v)
            assert n == 1 and np.array_equal(g.store[7], distance(v[5]))
            assert np.array_equal(d, ask_dense(v, START))
    print(
        "Verified 192 repair updates against full transverse and volume transforms",
        flush=True,
    )


def inputs(c, site, manifest):
    if c in ("Bonn", "UW"):
        items = []
        for i, (name, h, z) in enumerate(load(site)):
            v = project(z)
            manifest.append(
                {
                    "site": site,
                    "i": i,
                    "name": name,
                    "sha256": h,
                    "volume": hashlib.sha256(v).hexdigest(),
                }
            )
            items.append((START, v))
        assert len(items) == 32
        return [items[i : i + 2] for i in range(0, 32, 2)]
    return [list(views(int(site), c))]


def run(out):
    repair_check()
    out.mkdir(parents=True, exist_ok=False)
    import psutil

    meta = {
        "system": platform.platform(),
        "processor": platform.processor(),
        "binary": hashlib.sha256(LIB.read_bytes()).hexdigest(),
        "loads": [],
    }
    rng = random.Random(941)
    manifest = []
    rows = []
    for c, sites in GROUPS.items():
        for site in sites:
            seq = inputs(c, site, manifest)
            gold = [[ask_dense(v, p) for p, v in pair] for pair in seq]
            psutil.cpu_percent()
            for rep in range(6):
                for i, (pair, answers) in enumerate(zip(seq, gold, strict=True)):
                    for m in rng.sample(MODES, len(MODES)):
                        g = Geometry(m)
                        for t, ((pos, v), ref) in enumerate(
                            zip(pair, answers, strict=True)
                        ):
                            a = time.perf_counter_ns()
                            d, n = g.query(pos, v)
                            cmd = choose(d)
                            dt = time.perf_counter_ns() - a
                            assert np.array_equal(d, ref) and np.array_equal(
                                cmd, choose(ref)
                            )
                            if rep and t:
                                rows.append(
                                    {
                                        "group": c,
                                        "site": site,
                                        "rep": rep,
                                        "i": i if len(seq) > 1 else t - 1,
                                        "mode": m,
                                        "ns": dt,
                                        "planes": n,
                                        "same": int(
                                            np.array_equal(answers[t - 1], ref)
                                        ),
                                    }
                                )
            meta["loads"].append(
                {"group": c, "site": site, "cpu_pct": psutil.cpu_percent()}
            )
        print(c, len(rows), flush=True)
    (out / "host.json").write_text(json.dumps(meta, indent=2) + "\n")
    save(out / "frames.csv", manifest)
    save(out / "runs.csv", rows)
    summary(out, out)


def summary(src, out):
    with (src / "runs.csv").open() as f:
        data = {}
        for r in csv.DictReader(f):
            key = r["group"], r["site"], int(r["i"]), r["mode"], int(r["rep"])
            assert key not in data and int(r["ns"]) > 0
            data[key] = int(r["ns"]), int(r["planes"]), int(r["same"])
    result = []
    all_sites = []
    for c, sites in GROUPS.items():
        k = 16 if c in ("Bonn", "UW") else 63
        by_site = []
        for site in sites:
            a = np.array(
                [
                    [[data.pop((c, site, i, m, p)) for p in range(1, 6)] for m in MODES]
                    for i in range(k)
                ]
            )
            assert np.all(a[:, :, :, 1:] == a[:, :, :1, 1:]) and np.all(
                a[:, :, :, 2] == a[:, :1, :1, 2]
            )
            n = a[:, :, 0, 1]
            assert np.all(n[:, 0] == n[:, 2]) and np.all(n[:, 3] == 23)
            joint = (n[:, 0] >= 20) & (n[:, 1] <= 3)
            same = a[:, 0, 0, 2]
            x = {
                "group": c,
                "site": site,
                "n": k,
                "joint": int(joint.sum()),
                "unchanged": int(same.sum()),
                "both": int((joint * same).sum()),
                "full20": int((n[:, 0] >= 20).sum()),
                "full": int(n[:, 0].sum()),
                "envelope": int(n[:, 1].sum()),
            }
            for j, m in enumerate(MODES):
                x[m] = np.median(a[:, j, :, 0], axis=1).mean() / 1000
            by_site.append(x)
        all_sites.extend(by_site)
        b = {"group": c, "sites": len(sites)}
        for col in list(x)[2:]:
            vals = [v[col] for v in by_site]
            b[col] = np.mean(vals) if col in MODES else sum(vals)
        result.append(b)
    assert not data
    save(out / "sites.csv", all_sites)
    save(out / "summary.csv", result)
    print((out / "summary.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
