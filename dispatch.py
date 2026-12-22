"""V36: periodic releases and deadline sampling, with process-isolated FIFO computation."""

import csv
import hashlib
import json
import multiprocessing as mp
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path
from time import perf_counter_ns as now

import numpy as np
import psutil
import scipy
from scipy.ndimage import distance_transform_edt

from planner_run import save

PERIOD = 20000000
MODES = ("commit", "rollback", "local", "dense")
ORIGIN = (128, 94)


def layout(seed):
    rng = np.random.default_rng(seed)
    a = np.zeros((256, 256), bool)
    a[[0, -1], :] = True
    a[:, [0, -1]] = True
    for i, j in rng.integers(15, 235, (25, 2)):
        a[i : i + 10, j : j + 3] = True
        a[i : i + 3, j : j + 10] = True
    a[122:135, 88:101] = False
    return a, rng.integers(25, 225, (28, 2)), rng.uniform(0, 6.28, (28, 2))


def observe(world, t, p):
    a, c, phase = world
    y, x = p
    b = a.copy()
    for i, j in c + np.rint(15 * np.sin(t * 0.12 + phase)).astype(int):
        b[i : i + 9, j : j + 5] = True
    view = np.zeros_like(b)
    r = np.s_[max(0, y - 96) : y + 97, max(0, x - 96) : x + 97]
    view[r] = b[r]
    return view


def edt(a):
    if not a.any():
        return np.full(a.shape, 256, np.uint16)
    return np.rint(np.minimum(distance_transform_edt(~a), 16) ** 2).astype(np.uint16)


def query(a, p, cache, mode):
    y, x = p
    if mode == "local":
        return edt(a[y - 19 : y + 20, x - 19 : x + 20])[16:23, 16:23], {}, 1
    nxt = {}
    fields = np.empty_like(a, dtype=np.uint16)
    builds = 0
    for i in range(0, 256, 64):
        for j in range(0, 256, 64):
            l = max(i - 16, 0)
            r = max(j - 16, 0)
            tile = a[l : i + 80, r : j + 80]
            saved = cache.get((i, j))
            if mode == "dense" or saved is None or not np.array_equal(saved[0], tile):
                saved = (
                    tile.copy(),
                    edt(tile)[i - l : i - l + 64, j - r : j - r + 64].copy(),
                )
                builds += 1
            nxt[i, j] = saved
            fields[i : i + 64, j : j + 64] = saved[1]
    return fields[y - 3 : y + 4, x - 3 : x + 4], nxt, builds


def proposal(d, p, t):
    goal = (175, 190) if t < 40 else (80, 73)
    candidates = []
    for j in range(9):
        y, x = divmod(j, 3)
        u, v = y - 1, x - 1
        delta = (p[0] + u - goal[0]) ** 2 + (p[1] + v - goal[1]) ** 2
        if d[y + 2, x + 2] >= 4:
            candidates.append((delta, -int(d[y + 2, x + 2]), j))
    return min(candidates)[2] if candidates else 4


def worker(requests, replies):
    replies.send("ready")
    while True:
        job = requests.recv()
        if job is None:
            return
        seed, mode = job
        world = layout(seed)
        cache = {}
        replies.send("ready")
        for t in range(80):
            point, deadline = requests.recv()
            start = now()
            cpu = time.process_time_ns()
            a = observe(world, t, point)
            sensed = now()
            d, nxt, n = query(a, point, cache, mode)
            mapped = now()
            j = proposal(d, point, t)
            dg = hashlib.sha256(d.tobytes()).hexdigest()
            cpu = time.process_time_ns() - cpu
            finish = now()
            rollback = int(mode == "rollback" and finish > deadline)
            if not rollback:
                cache = nxt
            replies.send((t, start, sensed, mapped, finish, cpu, n, j, dg, rollback))


def move(p, j):
    return (p[0] + j // 3 - 1, p[1] + j % 3 - 1)


def sleep_until(instant):
    while (left := instant - now()) > 0:
        time.sleep(left / 1e9)


def runone(sender, receiver, seed, mode):
    sender.send((seed, mode))
    assert receiver.recv() == "ready"
    received = {}
    lock = threading.Lock()

    def collect():
        for tick in range(80):
            ans = receiver.recv()
            with lock:
                assert ans[0] == tick
                received[tick] = (*ans[1:], now())

    sampler = threading.Thread(target=collect)
    sampler.start()
    p = ORIGIN
    last = 4
    rows = []
    origin = now() + 10000000
    for t in range(80):
        due = origin + t * PERIOD
        deadline = due + PERIOD
        sleep_until(due)
        release = now()
        sender.send((p, deadline))
        sent = now()
        sleep_until(deadline)
        with lock:
            v = received.get(t)
            delivery = v is not None and v[-1] <= deadline
            j = v[6] if delivery else last
            after = move(p, j)
            applied = now()
        rows.append(
            [
                t,
                due,
                release,
                sent,
                deadline,
                *p,
                last,
                int(not delivery),
                j,
                *after,
                applied,
            ]
        )
        p = after
        last = j
    sampler.join(10)
    assert len(received) == 80
    cols = [
        "tick",
        "due",
        "release",
        "sent",
        "deadline",
        "y",
        "x",
        "held",
        "late",
        "action",
        "ny",
        "nx",
        "applied",
        "start",
        "sensed",
        "mapped",
        "finish",
        "cpu",
        "builds",
        "proposal",
        "digest",
        "rollback",
        "receipt",
    ]
    return [dict(zip(cols, r + list(received[r[0]]), strict=True)) for r in rows]


def verify(root, out):
    with (root / "ticks.csv").open() as f:
        rows = [
            {k: v if k in ("mode", "digest") else int(v) for k, v in r.items()}
            for r in csv.DictReader(f)
        ]
    assert len(rows) == 3200
    totals = []
    rng = np.random.default_rng(36101)
    for trial in range(10):
        seed = 46000 + trial // 2
        rep = trial % 2
        world = layout(seed)
        for order, mode in enumerate(rng.permutation(MODES).tolist()):
            g = [
                r
                for r in rows
                if r["seed"] == seed and r["rep"] == rep and r["mode"] == mode
            ]
            assert len(g) == 80
            p = ORIGIN
            last = 4
            cost = []
            prev = 0
            cache = {}
            for t, r in enumerate(g):
                assert (
                    order == r["order"]
                    and r["tick"] == t
                    and p == (r["y"], r["x"])
                    and last == r["held"]
                )
                assert (
                    r["due"] == g[0]["due"] + t * PERIOD
                    and r["deadline"] == r["due"] + PERIOD <= r["applied"]
                )
                assert r["sent"] >= r["release"] >= r["due"] and r["start"] >= max(
                    prev, r["release"]
                )
                assert (
                    r["start"]
                    <= r["sensed"]
                    <= r["mapped"]
                    <= r["finish"]
                    <= r["receipt"]
                )
                assert r["rollback"] == int(
                    mode == "rollback" and r["finish"] > r["deadline"]
                )
                prev = r["finish"]
                assert r["late"] == int(r["receipt"] > r["deadline"])
                view = observe(world, t, p)
                y, x = p
                yy, xx = np.nonzero(view[y - 19 : y + 20, x - 19 : x + 20])
                points = np.stack((yy, xx), 1)
                q = np.indices((7, 7)).reshape(2, -1).T + 16
                clear = (
                    np.square(q[:, None] - points)
                    .sum(2)
                    .min(1, initial=256)
                    .reshape(7, 7)
                    .astype(np.uint16)
                )
                assert hashlib.sha256(clear.tobytes()).hexdigest() == r["digest"]
                d, nxt, n = query(view, p, cache, mode)
                assert n == r["builds"] and np.array_equal(clear, d)
                if not r["rollback"]:
                    cache = nxt
                goal = (175, 190) if t < 40 else (80, 73)
                choices = []
                for j in range(9):
                    u, v = move(p, j)
                    dist = int(clear[3 + u - y, 3 + v - x])
                    if dist >= 4:
                        choices.append(
                            ((goal[0] - u) ** 2 + (goal[1] - v) ** 2, -dist, j)
                        )
                act = min(choices)[2] if choices else 4
                assert act == r["proposal"]
                last = last if r["late"] else act
                p = move(p, last)
                assert last == r["action"] and p == (r["ny"], r["nx"])
                cost.append((p[0] - goal[0]) ** 2 + (p[1] - goal[1]) ** 2)
            a = {
                "seed": seed,
                "rep": rep,
                "mode": mode,
                "order": order,
                "late": sum(r["late"] for r in g),
                "lost": sum(r["action"] != r["proposal"] for r in g),
                "rollback": sum(r["rollback"] for r in g),
                "overrun": sum(r["finish"] > r["deadline"] for r in g),
                "dispatch": sum(r["release"] >= r["deadline"] for r in g),
                "builds": sum(r["builds"] for r in g),
                "error": sum(cost),
            }
            for k, x, y in [
                ("elapsed", "receipt", "due"),
                ("jitter", "release", "due"),
                ("enqueue", "sent", "release"),
                ("queue_ipc", "start", "release"),
                ("worker", "finish", "start"),
                ("map", "mapped", "sensed"),
                ("wake", "applied", "deadline"),
            ]:
                v = [r[x] - r[y] for r in g]
                a[k + "_median_ns"] = np.median(v)
                a[k + "_max_ns"] = max(v)
            totals.append(a)
    save(out / "summary.csv", totals)
    for m in MODES:
        sub = [r for r in totals if r["mode"] == m]
        print(
            m,
            [
                (k, sum(r[k] for r in sub))
                for k in ["late", "lost", "rollback", "overrun", "dispatch", "builds"]
            ],
            np.percentile([r["elapsed_median_ns"] for r in sub], [0, 50, 100]),
            flush=True,
        )


def measure(out):
    out.mkdir(exist_ok=False, parents=True)
    rng = np.random.default_rng(36101)
    info = {
        "os": platform.platform(),
        "python": platform.python_version(),
        "cpu": platform.processor(),
        "logical": psutil.cpu_count(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "clock": str(time.get_clock_info("perf_counter")),
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
    }
    (out / "host.json").write_text(json.dumps(info, indent=2))
    recv1, sender = mp.Pipe(False)
    receiver, send2 = mp.Pipe(False)
    proc = mp.Process(target=worker, args=(recv1, send2), daemon=True)
    proc.start()
    assert receiver.recv() == "ready"
    psutil.cpu_percent(interval=0.2)
    rows = []
    for trial in range(10):
        seed = 46000 + trial // 2
        rep = trial % 2
        for order, m in enumerate(rng.permutation(MODES).tolist()):
            g = runone(sender, receiver, seed, m)
            load = round(psutil.cpu_percent() * 10)
            rows.extend(
                {
                    "seed": seed,
                    "rep": rep,
                    "mode": m,
                    "order": order,
                    "cpu_permille": load,
                    **r,
                }
                for r in g
            )
        print(seed, rep, flush=True)
    sender.send(None)
    proc.join(5)
    assert proc.exitcode == 0
    save(out / "ticks.csv", rows)
    verify(out, out)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    measure(Path(sys.argv[1]))
