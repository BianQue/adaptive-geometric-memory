"""V36 dispatch, varying the radius of the exact map requested by a consumer."""

import csv
import hashlib
import multiprocessing as mp
import platform
import sys
import time
from itertools import product
from pathlib import Path

import numpy as np
import scipy
from scipy.ndimage import distance_transform_edt

import dispatch as d
from v37 import save


def field(view, p, cache, mode, r):
    y, x = p
    if mode == "local":
        y0, x0 = max(0, y - r - 16), max(0, x - r - 16)
        raw = d.edt(view[y0 : y + r + 17, x0 : x + r + 17])
        nxt = {}
        builds = 1
    else:
        _, nxt, builds = d.query(view, p, cache, mode)
        y0 = x0 = 0
        raw = np.empty_like(view, dtype=np.uint16)
        for (a, b), (_, data) in nxt.items():
            raw[a : a + 64, b : b + 64] = data
    return (
        raw[max(0, y - r) - y0 : y + r + 1 - y0, max(0, x - r) - x0 : x + r + 1 - x0],
        nxt,
        builds,
    )


def worker(rx, tx):
    tx.send("ready")
    while (job := rx.recv()) is not None:
        (seed, r), mode = job
        world = d.layout(seed)
        cache = {}
        tx.send("ready")
        for t in range(80):
            p, deadline = rx.recv()
            start = d.now()
            cpu = time.process_time_ns()
            view = d.observe(world, t, p)
            sensed = d.now()
            a, nxt, n = field(view, p, cache, mode, r)
            mapped = d.now()
            i, j = min(p[0], r), min(p[1], r)
            action = d.proposal(a[i - 3 : i + 4, j - 3 : j + 4], p, t)
            digest = hashlib.sha256(a.tobytes()).hexdigest()
            cpu = time.process_time_ns() - cpu
            finish = d.now()
            rollback = int(mode == "rollback" and finish > deadline)
            if not rollback:
                cache = nxt
            tx.send(
                (t, start, sensed, mapped, finish, cpu, n, action, digest, rollback)
            )


def schedule():
    rng = np.random.default_rng(48131)
    arms = list(product((3, 40, 80), ("local", "commit", "rollback")))
    for seed, rep in product(range(48000, 48005), range(2)):
        for order, k in enumerate(rng.permutation(9)):
            r, mode = arms[k]
            yield {"seed": seed, "rep": rep, "order": order, "radius": r, "mode": mode}


def measure(out):
    out.mkdir(parents=True, exist_ok=False)
    rx, sender = mp.Pipe(False)
    receiver, tx = mp.Pipe(False)
    child = mp.Process(target=worker, args=(rx, tx))
    child.start()
    assert receiver.recv() == "ready"
    records = []
    try:
        for trial in schedule():
            rows = d.runone(
                sender, receiver, (trial["seed"], trial["radius"]), trial["mode"]
            )
            records.extend([{**trial, **r} for r in rows])
    finally:
        sender.send(None)
        child.join(10)
    assert child.exitcode == 0
    save(out / "ticks.csv", records)
    save(
        out / "system.csv",
        [
            {
                "system": platform.platform(),
                "cpu": platform.processor(),
                "python": platform.python_version(),
                "numpy": np.__version__,
                "scipy": scipy.__version__,
            }
        ],
    )


def verify(root, out):
    with (root / "ticks.csv").open() as f:
        records = [
            {k: v if k in ("mode", "digest") else int(v) for k, v in row.items()}
            for row in csv.DictReader(f)
        ]
    assert len(records) == 7200
    trials = []
    for k, trial in enumerate(schedule()):
        rows = records[k * 80 : (k + 1) * 80]
        world = d.layout(trial["seed"])
        r = trial["radius"]
        p = d.ORIGIN
        last = 4
        prev = 0
        tags = {}
        for t, row in enumerate(rows):
            assert (
                all(row[key] == v for key, v in trial.items())
                and row["tick"] == t
                and p == (row["y"], row["x"])
                and last == row["held"]
            )
            due = rows[0]["due"] + 20000000 * t
            end = due + 20000000
            assert (
                due == row["due"] <= row["release"] <= row["sent"]
                and end == row["deadline"] <= row["applied"]
            )
            assert (
                max(prev, row["release"])
                <= row["start"]
                <= row["sensed"]
                <= row["mapped"]
                <= row["finish"]
                <= row["receipt"]
            )
            prev = row["finish"]
            assert row["late"] == int(row["receipt"] > end) and row["rollback"] == int(
                trial["mode"] == "rollback" and prev > end
            )
            view = d.observe(world, t, p)
            y, x = p
            if trial["mode"] != "local":
                tiles = {
                    (i, j): view[
                        max(i - 16, 0) : i + 80, max(j - 16, 0) : j + 80
                    ].tobytes()
                    for i, j in product(range(0, 256, 64), repeat=2)
                }
                assert row["builds"] == sum(tags.get(q) != a for q, a in tiles.items())
                if not row["rollback"]:
                    tags = tiles
            else:
                assert row["builds"] == 1
            grid = np.minimum(256, np.rint(distance_transform_edt(~view) ** 2)).astype(
                "uint16"
            )
            assert (
                hashlib.sha256(
                    grid[max(y - r, 0) : y + r + 1, max(x - r, 0) : x + r + 1].tobytes()
                ).hexdigest()
                == row["digest"]
            )
            assert (
                d.proposal(grid[y - 3 : y + 4, x - 3 : x + 4], p, t) == row["proposal"]
            )
            last = last if row["late"] else row["proposal"]
            p = d.move(p, last)
            assert last == row["action"] and p == (row["ny"], row["nx"])
        latency = [(q["receipt"] - q["due"]) / 1e6 for q in rows]
        trials.append(
            {
                **trial,
                "median": np.median(latency),
                "max": max(latency),
                "late": sum(q["late"] for q in rows),
                "changed": sum(q["action"] != q["proposal"] for q in rows),
                "rollback": sum(q["rollback"] for q in rows),
            }
        )
    report = []
    for radius, mode in product((3, 40, 80), ("local", "commit", "rollback")):
        g = [r for r in trials if (r["radius"], r["mode"]) == (radius, mode)]
        baseline = [r for r in trials if (r["radius"], r["mode"]) == (radius, "commit")]
        delta = np.array(
            [a["median"] - b["median"] for a, b in zip(g, baseline, strict=True)]
        )
        report.append(
            {
                "radius": radius,
                "mode": mode,
                "median_ms": np.median([r["median"] for r in g]),
                "max_ms": max(r["max"] for r in g),
                "median_delta_to_commit": np.median(delta),
                "faster_trials": int(sum(delta < 0)),
                **{
                    f"{q}_{p}": sum(r[q] for r in g if r["rep"] == p)
                    for p in (0, 1)
                    for q in ("late", "changed", "rollback")
                },
            }
        )
    out.mkdir(exist_ok=True, parents=True)
    save(out / "trials.csv", trials)
    save(out / "summary.csv", report)
    print((out / "summary.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    root = Path(sys.argv[1])
    if len(sys.argv) == 2:
        measure(root)
    verify(root, Path(sys.argv[2]) if len(sys.argv) > 2 else root)
