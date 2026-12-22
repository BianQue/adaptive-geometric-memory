import csv
import hashlib
import random
import sys
import time
from pathlib import Path

import numpy as np

from planner_run import save
from tum import frames
from volume import NATIVE, START, UNIQUE, Geometry, choose, distance

SITES = ("desk", "plant", "cabinet")
Y, X = np.mgrid[0:480:4, 0:640:4]
U = (X - 319.5) / 525
V = (Y - 239.5) / 525


def project(z):
    d = z[::4, ::4] * 0.01
    a = np.rint(d).astype(int) + 4
    b = np.rint(U * d).astype(int) + 24
    c = np.rint(V * d).astype(int) + 18
    valid = (d > 0) & (a < 23) & (b >= 0) & (b < 48) & (c >= 0) & (c < 36)
    view = np.zeros((23, 48, 36), bool)
    view[a[valid], b[valid], c[valid]] = True
    return view


def sources():
    digests = {}
    for manifest in ("desk", "transfer"):
        for line in Path("expanded/" + manifest + ".sha256").read_text().splitlines():
            sha, name = line.split()
            digests[Path(name).stem] = sha
    for site in SITES:
        path = Path("data") / (site + ".tgz")
        with path.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == digests[site]
        seq = sorted(frames(path), key=lambda a: a[0])[:100]
        assert len(seq) == len({t for t, _ in seq}) == 100
        yield site, seq


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    metadata = []
    rows = []
    rng = random.Random(23051)
    q = UNIQUE + [4, 24, 18]
    for site, seq in sources():
        gold = {}
        for stamp, z in seq:
            a = project(z)
            d = distance(a)[tuple(q.T)]
            gold[stamp] = d
            metadata.append(
                {
                    "site": site,
                    "stamp": stamp,
                    "hits": int(a.sum()),
                    "occupancy": hashlib.sha256(a).hexdigest(),
                    "answer": hashlib.sha256(d).hexdigest(),
                }
            )
        for order, items in [("forward", seq), ("reverse", seq[::-1])]:
            for rep in range(6):
                for m in rng.sample(list(NATIVE), 3):
                    init = time.perf_counter_ns()
                    store = Geometry(m)
                    setup = time.perf_counter_ns() - init
                    prev = None
                    for t, (stamp, z) in enumerate(items):
                        start = time.perf_counter_ns()
                        a = project(z)
                        mid = time.perf_counter_ns()
                        d, n = store.query(START, a)
                        cmd = choose(d)
                        end = time.perf_counter_ns()
                        assert np.array_equal(d, gold[stamp])
                        dirty = (
                            23 if prev is None else int((a != prev).any((1, 2)).sum())
                        )
                        prev = a
                        assert n == (23 if m == "rebuild" else dirty)
                        if rep:
                            rows.append(
                                {
                                    "site": site,
                                    "order": order,
                                    "rep": rep,
                                    "mode": m,
                                    "t": t,
                                    "stamp": stamp,
                                    "dirty": dirty,
                                    "built": n,
                                    "setup": setup if not t else 0,
                                    "project": mid - start,
                                    "decide": end - mid,
                                    "dy": int(cmd[1]),
                                    "dz": int(cmd[2]),
                                }
                            )
        print("depth sequence", site, flush=True)
    save(out / "frames.csv", metadata)
    save(out / "runs.csv", rows)
    summarize(out / "runs.csv", out)


def summarize(path, out):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    assert (
        len(rows)
        == len(
            {tuple(r[k] for k in ("site", "order", "rep", "mode", "t")) for r in rows}
        )
        == 9000
    )
    results = []
    for site in SITES:
        for order in ("forward", "reverse"):
            for m in NATIVE:
                group = [
                    r
                    for r in rows
                    if r["site"] == site and r["order"] == order and r["mode"] == m
                ]
                totals = []
                for p in range(1, 6):
                    g = [r for r in group if int(r["rep"]) == p]
                    assert len(g) == 100
                    totals.append(
                        [
                            sum(int(r[k]) for r in g)
                            for k in ("dirty", "setup", "project", "decide")
                        ]
                    )
                a = np.array(totals)
                v = {"site": site, "order": order, "mode": m, "planes": int(a[0, 0])}
                for name, data in [
                    ("decide", a[:, 3]),
                    ("project", a[:, 2]),
                    ("total", a[:, 1:].sum(1)),
                ]:
                    for label, fn in [
                        ("median", np.median),
                        ("min", np.min),
                        ("max", np.max),
                    ]:
                        v[name + "_" + label] = fn(data) / 1e6
                results.append(v)
    save(out / "summary.csv", results)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
