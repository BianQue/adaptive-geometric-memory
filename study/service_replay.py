"""V29: measured decision time under recorded frame spacing."""

import csv
import hashlib
import json
import platform
import sys
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import scipy
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

from depth_stream import TUM, read_movie
from planner_run import save

ARMS = ("whole", "crop", "tiles", "rebuild")
Q = np.s_[160:320, 240:400]
H = np.s_[144:336, 224:416]
XY = np.indices((160, 160)).reshape(2, -1).T + 16


def edt(mask):
    if not mask.any():
        return np.full(mask.shape, 256, np.uint16)
    return np.rint(np.minimum(distance_transform_edt(~mask), 16) ** 2).astype(np.uint16)


def reference(mask):
    coords = np.argwhere(mask[H])
    if not len(coords):
        return np.full((160, 160), 256, np.uint16)
    d = cKDTree(coords).query(XY, distance_upper_bound=16)[0]
    return np.rint(np.minimum(d, 16) ** 2).reshape(160, 160).astype(np.uint16)


def decide(z, mode, cache):
    mask = (z == 0) | (z <= 2000)
    work = 0
    if mode in ("whole", "crop", "rebuild"):
        part = mask[H] if mode == "crop" else mask
        if mode == "rebuild" or 0 not in cache or not np.array_equal(cache[0][0], part):
            field = edt(part)
            cache[0] = (part.copy(), field)
            work = part.size
        value = cache[0][1][16:-16, 16:-16] if mode == "crop" else cache[0][1][Q]
    else:
        value = np.empty((160, 160), np.uint16)
        for y in range(0, 160, 40):
            for x in range(0, 160, 40):
                part = mask[144 + y : 216 + y, 224 + x : 296 + x]
                if (y, x) not in cache or not np.array_equal(cache[y, x][0], part):
                    cache[y, x] = (part.copy(), edt(part)[16:-16, 16:-16].copy())
                    work += part.size
                value[y : y + 40, x : x + 40] = cache[y, x][1]
    return value, int(value.argmax()), work


def digest(value):
    return hashlib.sha256(value.tobytes()).hexdigest()


def step(p, target, late):
    if late:
        return p
    y, x = divmod(p, 160)
    a, b = divmod(target, 160)
    return p + 160 * ((a > y) - (a < y)) + (b > x) - (b < x)


def summary(src, out):
    with (src / "ticks.csv").open() as f:
        rows = list(csv.DictReader(f))
    report = []
    for name in TUM:
        part = [r for r in rows if r["scene"] == name]
        n = len(part) // 20
        assert n == 158 and len(part) == n * 20
        for rep in range(5):
            groups = {}
            for m in ARMS:
                rr = [r for r in part if r["mode"] == m and int(r["rep"]) == rep]
                assert [int(r["tick"]) for r in rr] == list(range(1, n + 1))
                p = 12880
                for r in rr:
                    late = int(r["ns"]) > int(r["budget_ns"])
                    assert int(r["late"]) == late and int(r["before"]) == p
                    p = step(p, int(r["target"]), late)
                    assert int(r["after"]) == p
                groups[m] = rr
            b = groups["crop"]
            for j in range(n):
                for key in ("target", "digest", "remote", "stable", "budget_ns"):
                    assert len({v[j][key] for v in groups.values()}) == 1
            for m, rr in groups.items():
                diff = [j for j in range(n) if rr[j]["late"] != b[j]["late"]]
                action = [
                    j
                    for j in diff
                    if int(rr[j]["after"]) - int(rr[j]["before"])
                    != int(b[j]["after"]) - int(b[j]["before"])
                ]
                report.append(
                    {
                        "scene": name,
                        "rep": rep,
                        "mode": m,
                        "n": n,
                        "remote": sum(int(r["remote"]) for r in rr),
                        "stable": sum(int(r["stable"]) for r in rr),
                        "miss": sum(int(r["late"]) for r in rr),
                        "median_ns": int(np.median([int(r["ns"]) for r in rr])),
                        "work": sum(int(r["work"]) for r in rr),
                        "different_delivery": len(diff),
                        "different_action": len(action),
                        "remote_action": sum(int(rr[j]["remote"]) for j in action),
                        "end": int(rr[-1]["after"]),
                    }
                )
    save(out / "summary.csv", report)
    for name in TUM:
        for m in ARMS:
            g = [r for r in report if r["scene"] == name and r["mode"] == m]
            print(
                name,
                m,
                g[0]["remote"],
                g[0]["stable"],
                [r["miss"] for r in g],
                [r["remote_action"] for r in g],
                flush=True,
            )


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    records = []
    inputs = []
    order = np.random.default_rng(29001)
    for name in TUM:
        movie, keys, index = read_movie(name)
        assert len(keys) == 160 and min(np.diff(keys)) > 0
        inputs.extend(index)
        masks = movie <= 2000
        refs = [reference(mask) for mask in masks]
        remote = [
            int(np.array_equal(m[H], p[H]) and not np.array_equal(m, p))
            for m, p in zip(masks[1:], masks[:-1], strict=True)
        ]
        for rep in range(5):
            for pos, mode in enumerate(order.permutation(ARMS).tolist()):
                cache = {}
                assert np.array_equal(decide(movie[0], mode, cache)[0], refs[0])
                p = 12880
                for t in range(1, 159):
                    start = perf_counter_ns()
                    value, target, work = decide(movie[t], mode, cache)
                    ns = perf_counter_ns() - start
                    assert np.array_equal(value, refs[t]) and target == refs[t].argmax()
                    budget = (keys[t + 1] - keys[t]) * 1000
                    q = step(p, target, ns > budget)
                    records.append(
                        {
                            "scene": name,
                            "rep": rep,
                            "order": pos,
                            "mode": mode,
                            "tick": t,
                            "budget_ns": budget,
                            "ns": ns,
                            "late": int(ns > budget),
                            "work": work,
                            "remote": remote[t - 1],
                            "stable": int(np.array_equal(refs[t], refs[t - 1])),
                            "target": target,
                            "before": p,
                            "after": q,
                            "digest": digest(value),
                        }
                    )
                    p = q
        print("scored", name, flush=True)
    save(out / "inputs.csv", inputs)
    save(out / "ticks.csv", records)
    (out / "host.json").write_text(
        json.dumps(
            [
                platform.platform(),
                platform.processor(),
                platform.python_version(),
                np.__version__,
                scipy.__version__,
            ]
        )
    )
    summary(out, out)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
