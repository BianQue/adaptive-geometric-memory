"""V53: direct tile extraction. d.runone supplies the V36 release and receiver."""

import csv
import hashlib
import multiprocessing as mp
import platform
import sys
import time
from itertools import product
from pathlib import Path

import numpy as np
import psutil
import scipy
from scipy.ndimage import distance_transform_edt

import dispatch as d
from v37 import save

MODES = ("local", "commit", "rollback", "demand")
RADII = (3, 40, 80)
KEYS = tuple(product(range(0, 256, 64), repeat=2))
STAGES = ("validated", "updated", "assembled")


def schedule():
    rng = np.random.default_rng(53127)
    arms = list(product(RADII, MODES))
    for seed, rep in product(range(48000, 48005), range(2)):
        for order, index in enumerate(rng.permutation(len(arms))):
            r, mode = arms[index]
            yield {"seed": seed, "rep": rep, "order": order, "radius": r, "mode": mode}


def field(view, p, cache, mode, r):
    y, x = p
    top, left = max(0, y - r), max(0, x - r)
    end, right = min(256, y + r + 1), min(256, x + r + 1)
    if mode == "local":
        a, b = max(0, top - 16), max(0, left - 16)
        crop = view[a : end + 16, b : right + 16]
        checked = d.now()
        block = d.edt(crop)
        built = d.now()
        square = block[top - a : end - a, left - b : right - b].copy()
        return square, {}, (1, checked, built, d.now())
    requested = tuple(
        product(range(top // 64 * 64, end, 64), range(left // 64 * 64, right, 64))
    )
    dirty = []
    for i, j in requested if mode == "demand" else KEYS:
        a, b = max(0, i - 16), max(0, j - 16)
        tile = view[a : i + 80, b : j + 80]
        old = cache.get((i, j))
        if old is None or not np.array_equal(tile, old[0]):
            dirty.append((i, j, i - a, j - b, tile))
    checked = d.now()
    nxt = cache.copy()
    for i, j, dy, dx, tile in dirty:
        nxt[i, j] = (tile.copy(), d.edt(tile)[dy : dy + 64, dx : dx + 64].copy())
    built = d.now()
    square = np.empty((end - top, right - left), dtype=np.uint16)
    for i, j in requested:
        a, b = max(i, top), max(j, left)
        h, w = min(end, i + 64) - a, min(right, j + 64) - b
        square[a - top : a - top + h, b - left : b - left + w] = nxt[i, j][1][
            a - i : a - i + h, b - j : b - j + w
        ]
    return square, nxt, (len(dirty), checked, built, d.now())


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
            a, nxt, stamps = field(view, p, cache, mode, r)
            mapped = d.now()
            i, j = min(p[0], r), min(p[1], r)
            action = d.proposal(a[i - 3 : i + 4, j - 3 : j + 4], p, t)
            digest = hashlib.sha256(a).hexdigest()
            cpu = time.process_time_ns() - cpu
            finish = d.now()
            rollback = int(mode == "rollback" and finish > deadline)
            if not rollback:
                cache = nxt
            tx.send(
                (
                    t,
                    start,
                    sensed,
                    mapped,
                    finish,
                    cpu,
                    stamps,
                    action,
                    digest,
                    rollback,
                )
            )


def measure(out):
    out.mkdir(parents=True, exist_ok=False)
    rx, sender = mp.Pipe(False)
    receiver, tx = mp.Pipe(False)
    child = mp.Process(target=worker, args=(rx, tx), daemon=True)
    child.start()
    assert receiver.recv() == "ready"
    records = []
    load = psutil.cpu_percent(interval=0.5)
    try:
        for trial in schedule():
            rows = d.runone(
                sender, receiver, (trial["seed"], trial["radius"]), trial["mode"]
            )
            usage = psutil.cpu_percent()
            for row in rows:
                builds, *stamps = row.pop("builds")
                records.append(
                    {
                        **trial,
                        "host_load": usage,
                        "builds": builds,
                        **dict(zip(STAGES, stamps, strict=True)),
                        **row,
                    }
                )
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
                "logical": psutil.cpu_count(),
                "before_cpu_pct": load,
                "python": platform.python_version(),
                "numpy": np.__version__,
                "scipy": scipy.__version__,
            }
        ],
    )


def verify(root, out):
    with (root / "ticks.csv").open() as f:
        records = [
            {
                k: v if k in ("mode", "digest", "host_load") else int(v)
                for k, v in row.items()
            }
            for row in csv.DictReader(f)
        ]
    assert len(records) == 9600
    trials = []
    reference = {}
    for k, trial in enumerate(schedule()):
        rows = records[k * 80 : (k + 1) * 80]
        world = d.layout(trial["seed"])
        r = trial["radius"]
        p = d.ORIGIN
        last = 4
        prev = 0
        tags = {}
        different = 0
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
                <= row["validated"]
                <= row["updated"]
                <= row["assembled"]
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
            different += int(
                reference.setdefault((trial["seed"], trial["rep"], r, t), p) != p
            )
            if trial["mode"] != "local":
                tiles = {
                    (i, j): view[
                        max(i - 16, 0) : i + 80, max(j - 16, 0) : j + 80
                    ].tobytes()
                    for i, j in KEYS
                    if trial["mode"] != "demand"
                    or (y - r < i + 64 and y + r >= i and x - r < j + 64 and x + r >= j)
                }
                assert row["builds"] == sum(tags.get(q) != a for q, a in tiles.items())
                if not row["rollback"]:
                    tags.update(tiles)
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
        parts = {
            name: np.median([q[b] - q[a] for q in rows]) / 1e3
            for name, a, b in [
                ("queue", "due", "start"),
                ("sense", "start", "sensed"),
                ("validate", "sensed", "validated"),
                ("update", "validated", "updated"),
                ("assembly", "updated", "assembled"),
                ("query", "assembled", "finish"),
                ("return", "finish", "receipt"),
            ]
        }
        trials.append(
            {
                **trial,
                "median": np.median(latency),
                "max": max(latency),
                "late": sum(q["late"] for q in rows),
                "changed": sum(q["action"] != q["proposal"] for q in rows),
                "rollback": sum(q["rollback"] for q in rows),
                "pose_diff": different,
                "builds": sum(q["builds"] for q in rows),
                "load": float(rows[0]["host_load"]),
                **parts,
            }
        )
    report = []
    for radius, mode in product(RADII, MODES):
        g = [r for r in trials if (r["radius"], r["mode"]) == (radius, mode)]
        base = [r for r in trials if (r["radius"], r["mode"]) == (radius, "local")]
        delta = np.array(
            [a["median"] - b["median"] for a, b in zip(g, base, strict=True)]
        )
        report.append(
            {
                "radius": radius,
                "mode": mode,
                **{key: np.median([r[key] for r in g]) for key in ("median", *parts)},
                "min_median": min(r["median"] for r in g),
                "max_median": max(r["median"] for r in g),
                "max_ms": max(r["max"] for r in g),
                "local_faster": int(sum(delta > 0)),
                "min_gap": min(delta),
                "max_gap": max(delta),
                **{
                    q: sum(row[q] for row in g)
                    for q in ("late", "changed", "rollback", "pose_diff", "builds")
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
