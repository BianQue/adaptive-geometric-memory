"""Audit and summarize V8 archives without generating new timings."""

import csv
import gzip
import hashlib
import itertools
import json
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume import Geometry, Tunnel, choose
from volume_clock import ARMS, FIELDS, PASSES, SEEDS, SLICES, jobs
from volume_dynamics import run_episode, scene
from volume_roi import ask_dense


def episodes(src):
    host = json.loads((src / "host.json").read_text())
    for (rep, keys), meta in zip(jobs(), host["passes"], strict=True):
        path = src / f"pass{rep}.csv.gz"
        assert (
            meta["pass"] == rep
            and hashlib.sha256(path.read_bytes()).hexdigest() == meta["sha256"]
        )
        count = 0
        with gzip.open(path, "rt") as f:
            it = csv.reader(f)
            assert next(it) == FIELDS
            groups = itertools.groupby(it, key=lambda r: r[:5])
            for key, (prefix, sub) in zip(keys, groups, strict=True):
                assert prefix == list(map(str, key))
                rows = [
                    [
                        *map(int, r[5:18]),
                        *map(float, r[18:24]),
                        int(r[24]),
                        int(r[25]),
                        r[26],
                    ]
                    for r in sub
                ]
                count += len(rows)
                yield rep, key, rows
        assert count == meta["ticks"]


def reduce_run(rep, key, rows):
    seed, us, case, mode, phase = key
    ticks = len(rows)
    assert 1 <= ticks <= 95 and (ticks == 95 or rows[-1][19] + rows[-1][20] == 1)
    changed = late = switch = both = off = 0
    previous = 0
    cmd = [0, 0, 0]
    for i, r in enumerate(rows):
        t, x, y = r[:3]
        k = (i - 1 - phase) % 60
        hit = 1 <= i <= 60 and (
            (case == "burst" and k < 6) or (case == "spaced" and k % 10 == 0)
        )
        tag = (1 if y >= 24 else 46) if hit else 0
        flip = tag != previous
        previous = tag
        assert t == i and r[11] > 0 and r[10] == int(bool(i and r[11] > us * 1000))
        assert (i == ticks - 1 or not (r[19] or r[20])) and 0 <= r[12] <= 23
        if not i:
            assert r[12] == 23
        elif mode == "cache":
            assert abs(x - rows[i - 1][1]) <= 1 and (
                r[12] >= 20 if flip else r[12] <= 3
            )
        if not r[10]:
            cmd = r[4:7]
        assert r[7:10] == cmd
        changed += int(cmd != r[4:7])
        late += r[10]
        both += flip * r[10]
        switch += flip
        off += int(not hit) * r[10]
    return {
        "rep": rep,
        "seed": seed,
        "us": us,
        "case": case,
        "mode": mode,
        "ticks": ticks,
        "boundaries": ticks - 1,
        "switch": switch,
        "late_switch": both,
        "stable": ticks - 1 - switch,
        "late_stable": late - both,
        "miss": late,
        "off": off,
        "effective": changed,
        "contact": rows[-1][19],
        "goal": rows[-1][20],
    }


def summarize(src, out):
    out.mkdir(parents=True, exist_ok=False)
    records = [reduce_run(*v) for v in episodes(src)]
    assert len(records) == len(PASSES) * len(SEEDS) * len(SLICES) * len(ARMS)
    save(out / "episodes.csv", records)
    metrics = list(records[0])[5:]
    bypass = []
    totals = []
    stats = []
    boot = np.random.default_rng(82419).integers(len(SEEDS), size=(10000, len(SEEDS)))
    for us in SLICES:
        risk = {}
        for c, m in ARMS:
            group = sorted(
                (r for r in records if (r["us"], r["case"], r["mode"]) == (us, c, m)),
                key=lambda r: (r["rep"], r["seed"]),
            )
            risk[c, m] = np.array([r["contact"] for r in group]).reshape(
                len(PASSES), len(SEEDS)
            )
            for p in [*PASSES, None]:
                sub = [r for r in group if p is None or r["rep"] == p]
                row = dict(
                    us=us,
                    case=c,
                    mode=m,
                    n=len(sub),
                    **{k: sum(r[k] for r in sub) for k in metrics},
                )
                if p is None:
                    totals.append(row)
                else:
                    bypass.append(dict(rep=p, **row))
        for name, other in [
            ("spaced-burst", ("burst", "cache")),
            ("full-envelope", ("spaced", "roi")),
        ]:
            d = risk["spaced", "cache"] - risk[other]
            lo, hi = np.percentile(d.mean(0)[boot].mean(1), [2.5, 97.5])
            stats.append(
                dict(
                    us=us,
                    contrast=name,
                    mean=d.mean(),
                    lo=lo,
                    hi=hi,
                    **{f"pass{p}": x for p, x in enumerate(d.mean(1), 1)},
                )
            )
    save(out / "passes.csv", bypass)
    save(out / "summary.csv", totals)
    save(out / "tests.csv", stats)
    print((out / "tests.csv").read_text(), flush=True)


def replay(src):
    model = scene()
    seen = {}
    total = 0
    for rep, (seed, us, case, mode, phase), a in episodes(src):
        reference = run_episode(
            model, seed, "rebuild", 0, "coast", forced=[v[10] for v in a]
        )
        world = Tunnel(seed, "moving")
        for r, b in zip(a, reference, strict=True):
            total += 1
            assert r[:11] == b[:11] and r[19:] == b[19:]
            assert (
                max(abs(x - y) for x, y in zip(r[13:19], b[13:19], strict=True)) < 1e-10
            )
            t, x, y, z = r[:4]
            key = (seed, t, x, y, z)
            if key not in seen:
                view = world.step(t)[x - 4 : x + 19]
                d = ask_dense(view, [x, y, z])
                seen[key] = (
                    hashlib.blake2b(d, digest_size=16).hexdigest(),
                    choose(d).tolist(),
                )
            assert seen[key] == (r[-1], r[4:7])
    print(
        "Clean rebuild and dense checks:",
        total,
        "ticks,",
        len(seen),
        "distinct (layout,tick,cell) states",
        flush=True,
    )


def exposure(src, out):
    totals = {}
    geo = Geometry("rebuild")
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        for key, group in itertools.groupby(
            csv.DictReader(f), key=lambda r: (int(r["seed"]), r["case"], r["mode"])
        ):
            seed, c, m = key
            world = Tunnel(seed, "moving")
            a = totals.setdefault(
                (c, m),
                {
                    "case": c,
                    "mode": m,
                    "runs": 0,
                    "censored": 0,
                    "miss": 0,
                    "effective": 0,
                },
            )
            a["runs"] += 1
            hits = 0
            last = [0, 0, 0]
            for row in group:
                t, x, y, z = (int(row[k]) for k in ["t", "x", "y", "z"])
                hits += int(row["tag"]) != 0
                d = choose(
                    geo.query([x, y, z], world.step(t)[x - 4 : x + 19])[0]
                ).tolist()
                if int(row["late"]):
                    a["miss"] += 1
                    a["effective"] += int(last != d)
                else:
                    last = d
            a["censored"] += int(c != "intact" and hits < 6)
    save(out / "exposure.csv", list(totals.values()))
    print((out / "exposure.csv").read_text(), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    data, target = map(Path, sys.argv[1:3])
    summarize(data, target)
    if "--v7" in sys.argv:
        exposure(Path("volume_results/transition"), target)
    if "--replay" in sys.argv:
        replay(data)
