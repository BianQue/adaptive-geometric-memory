"""V42. Replay V34 under a common, simultaneous six-sector decision demand."""

import csv
import hashlib
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from planner_data import HASH, ROOT
from sector_test import SITES, blocks, plan

ARMS = [("commit", w) for w in (1, 2, 4, 6, 8, 16, 32)] + [
    ("rollback", 4),
    ("rollback", 32),
    ("local", 6),
]
T = np.arange(16)
QUERY = slice(13, 19)
PRIORITY = np.array([15, 16, 14, 17, 13, 18])
PROFILE = np.minimum(25, np.subtract.outer(np.arange(161), np.arange(161)) ** 2)
PROFILE[160] = 25


def steer(field):
    prefix = (field[:, PRIORITY, :60] == 25).cumprod(axis=2).sum(axis=2)
    best = prefix.max(axis=1)
    choice = np.where(best == 0, -1, PRIORITY[prefix.argmax(axis=1)])
    return choice, best == 60, (prefix == best[:, None]).sum(axis=1) > 1


def observe(scans, window, width):
    index = np.arange(32)
    rank = 31 - index if window % 2 else index
    start = (T[:, None] - 1) * width
    take = ((rank - start) % 32 < width) | (T[:, None] == 0)
    stamp = np.maximum.accumulate(take * T[:, None], axis=0)
    return scans[stamp, index], T[:, None] - stamp


def geometry(prefix, age, view, fresh):
    metrics = {
        "sectors": age.size,
        "age": age.sum(),
        "peak": age.max(initial=0),
        "stale": (age > 0).sum(),
        "changed": (view != fresh).sum(),
        "bin_l1": np.abs(view - fresh).sum(),
        "cell_l1": np.abs(PROFILE[view] - PROFILE[fresh]).sum(),
        "capped": (PROFILE[fresh] == 25).sum(),
    }
    return {prefix + k: int(v) for k, v in metrics.items()}


def replay(scans, window, phase, policy, width):
    budget = np.array(plan(phase)[0])
    fresh, saturated, tied = steer(PROFILE[scans])
    local = policy == "local"
    view, age = observe(scans, window, 32 if local else width)
    proposed = steer(PROFILE[view])[0]
    tags = np.full(32, -1)
    attempts = np.zeros(16, int)
    commits = np.zeros(16, int)
    delivered = np.zeros(16, bool)
    for t, cap in enumerate(budget):
        dirty = np.arange(13, 19) if local else np.flatnonzero(tags != view[t])
        work = dirty[:cap]
        attempts[t] = len(work)
        delivered[t] = len(dirty) <= cap
        if delivered[t] or policy != "rollback":
            tags[work] = view[t, work]
            commits[t] = len(work)
        if delivered[t]:
            scope = QUERY if local else slice(None)
            assert np.array_equal(tags[scope], view[t, scope])

    first = int(T[delivered].min(initial=16))
    bounded = policy == "commit" and np.any(budget.cumsum() >= 32 + width * T)
    bound = int(np.argmax(budget.cumsum() >= 32 + width * T)) if bounded else -1
    assert bound < 0 or first <= bound
    last = np.maximum.accumulate(np.where(delivered, T, -1))
    issued = np.append(proposed, -1)[last]
    cold = last < 0
    held = ~delivered & ~cold
    diff = issued != fresh
    metrics = {
        "demand": 16,
        "capacity": budget.sum(),
        "attempted": attempts.sum(),
        "committed": commits.sum(),
        "busy": (attempts == budget).sum(),
        "misses": (~delivered).sum(),
        "censored": first == 16,
        "saturated": saturated.sum(),
        "ties": tied.sum(),
        "proposed_diff": (proposed != fresh).sum(),
        "issued_diff": diff.sum(),
        "delivered_diff": (diff & delivered).sum(),
        "cold": cold.sum(),
        "cold_diff": (diff & cold).sum(),
        "held": held.sum(),
        "held_diff": (diff & held).sum(),
        "hold_peak": (T - last)[held].max(initial=0),
        "unsat_diff": (diff & ~saturated).sum(),
    }
    row = dict(first=first, bound=bound, **{k: int(v) for k, v in metrics.items()})
    for prefix, ticks, sectors in [
        ("map_", slice(None), QUERY if local else slice(None)),
        ("query_", slice(None), QUERY),
        ("sent_", delivered, QUERY),
    ]:
        row.update(
            geometry(
                prefix, age[ticks, sectors], view[ticks, sectors], scans[ticks, sectors]
            )
        )
    return row


def write(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(out):
    source = ROOT / "2dslam.zip"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == HASH["2dslam"]
    rows = []
    groups = defaultdict(list)
    with zipfile.ZipFile(source) as z:
        for site in SITES:
            data = json.loads(z.read(site + "/test.json"))["scans"]
            scans = blocks([r["range_readings"] for r in data])
            for window in range(len(scans) // 16):
                x = scans[16 * window : 16 * window + 16]
                for phase in range(5):
                    for policy, width in ARMS:
                        stats = replay(x, window, phase, policy, width)
                        rows.append(
                            dict(
                                site=site,
                                window=window,
                                phase=phase,
                                policy=policy,
                                width=width,
                                **stats,
                            )
                        )
                        for label in (site, "all"):
                            groups[
                                label,
                                "vary" if phase < 4 else "constant",
                                policy,
                                width,
                            ].append(stats)
    summary = []
    for (site, service, policy, width), group in groups.items():
        totals = {
            k: (max if k.endswith("peak") else sum)(r[k] for r in group)
            for k in group[0]
            if k not in ("bound", "first")
        }
        summary.append(
            dict(
                site=site,
                service=service,
                policy=policy,
                width=width,
                schedules=len(group),
                bounded=sum(r["bound"] >= 0 for r in group),
                **totals,
            )
        )
    out.mkdir(parents=True, exist_ok=False)
    write(out / "windows.csv", rows)
    write(out / "summary.csv", summary)
    print(len(rows), "schedules,", len(rows) * 16, "decisions")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
