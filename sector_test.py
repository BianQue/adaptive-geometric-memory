"""V34. Prospectively bounded sector map with a separate bitset replay."""

import hashlib
import itertools
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

from planner_data import HASH, ROOT
from planner_run import save

SITES = ("fr079", "intel", "mit")
CAP = (6, 9, 7, 10)
ORDERS = ("forward", "reverse", "rollback")


def plan(phase):
    b = [CAP[(i + phase) % 4] if phase < 4 else 8 for i in range(16)]
    return (
        b,
        next(j for j in range(16) if sum(b[: j + 1]) >= 32 + 4 * j),
        next(j for j in range(16) if sum(b[: j + 1]) >= 32),
    )


def blocks(a):
    ranges = np.asarray(a, dtype=float)
    d = np.where(np.isfinite(ranges) & (ranges > 0) & (ranges < 8), ranges, 8.0)
    return np.array(
        [np.floor(20 * v.min(axis=1)) for v in np.array_split(d, 32, axis=1)], np.int16
    ).T


def update(t, reverse, limited):
    if not t or not limited:
        return list(range(32))
    return [
        (31 - i if reverse else i) for i in range((t - 1) % 8 * 4, (t - 1) % 8 * 4 + 4)
    ]


def simulate(x, window, phase, limit, order):
    b, deadline, early = plan(phase)
    tag = np.full(32, -1, dtype=int)
    observed = tag.copy()
    cache = np.zeros((32, 161), np.uint8)
    ticks = []
    for t, current in enumerate(x):
        ids = update(t, window % 2, limit)
        edits = int(np.sum(observed[ids] != current[ids]))
        observed[ids] = current[ids]
        dirty = np.flatnonzero(tag != observed)
        late = len(dirty) > b[t]
        if order == "reverse":
            dirty = dirty[::-1]
        selected = dirty[: 0 if late and order == "rollback" else b[t]]
        tag[selected] = observed[selected]
        cache[selected] = np.where(
            tag[selected, None] == 160,
            25,
            np.minimum(25, (tag[selected, None] - np.arange(161)) ** 2),
        )
        digest = "-"
        if not late:
            ref = np.full((32, 161), 25, np.uint8)
            for j, z in enumerate(observed):
                if z < 160:
                    for k in range(max(0, z - 4), min(161, z + 5)):
                        ref[j, k] = (k - z) ** 2
            assert np.array_equal(cache, ref)
            digest = hashlib.sha256(cache.tobytes()).hexdigest()
        ticks.append(
            {
                "tick": t,
                "capacity": b[t],
                "edits": edits,
                "dirty": len(dirty),
                "commits": sum(1 << int(i) for i in selected),
                "late": int(late),
                "digest": digest,
            }
        )
    first = next((r["tick"] for r in ticks if not r["late"]), 16)
    assert first >= early and (order != "rollback" or first == 16)
    return ticks, {
        "earliest": early,
        "bound": deadline,
        "first": first,
        "misses": sum(r["late"] for r in ticks),
        "censored": int(first == 16),
        "breach": int(first > deadline),
        "premise": sum(r["edits"] > 4 for r in ticks[1:]),
    }


def check(x, window, phase, limit, order, ticks):
    # Independent recurrence by sets of tags, without relying on residual counts.
    known = {}
    view = {}
    prev = set()
    for t, row in enumerate(ticks):
        cap = 8 if phase == 4 else (6, 9, 7, 10)[(t + phase) % 4]
        new = {
            i: int(d)
            for i, d in enumerate(x[t])
            if t == 0
            or not limit
            or ((31 - i if window % 2 else i) // 4) == (t - 1) % 8
        }
        changed = {i for i, d in new.items() if view.get(i) != d}
        view.update(new)
        need = {i for i, d in view.items() if known.get(i) != d}
        assert not t or need <= prev | changed
        assert (
            row["edits"] == len(changed)
            and row["dirty"] == len(need)
            and row["capacity"] == cap
        )
        assert row["late"] == (len(need) > cap)
        selection = (
            set(sorted(need, reverse=order == "reverse")[:cap])
            if len(need) <= cap or order != "rollback"
            else set()
        )
        assert sum(2**j for j in selection) == row["commits"]
        for j in selection:
            known[j] = view[j]
        prev = need - selection
        assert (known == view) == (not row["late"])


def trial():
    x = blocks(np.random.default_rng(41).uniform(0, 12, (16, 181)))
    for i, j, k, l in itertools.product(range(2), range(5), range(2), ORDERS):
        rows, s = simulate(x, i, j, k, l)
        check(x, i, j, k, l, rows)
        if k and l != "rollback":
            assert s["breach"] == 0
    print("Predict (phase, latest, earliest):", [(i, *plan(i)[1:]) for i in range(5)])


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    p = ROOT / "2dslam.zip"
    assert hashlib.sha256(p.read_bytes()).hexdigest() == HASH["2dslam"]
    meta = []
    ticks = []
    windows = []
    summary = []
    with zipfile.ZipFile(p) as src:
        for site in SITES:

            def ranges(split, site=site):
                return [
                    a["range_readings"]
                    for a in json.loads(src.read(site + "/" + split + ".json"))["scans"]
                ]

            def sig(a):
                return hashlib.sha256(np.array(a, "<f8").tobytes()).hexdigest()

            past = {sig(v) for v in ranges("train")}
            data = ranges("test")
            x = blocks(data)
            n = len(x) // 16
            assert n > 0
            meta.append(
                {
                    "site": site,
                    "scans": len(x),
                    "windows": n,
                    "unused": len(x) % 16,
                    "overlap": sum(sig(v) in past for v in data),
                    "hash": hashlib.sha256(x.astype("<i2").tobytes()).hexdigest(),
                }
            )
            for i, phase, limit, order in itertools.product(
                range(n), range(5), (1, 0), ORDERS
            ):
                section = x[16 * i : 16 * (i + 1)]
                rows, stat = simulate(section, i, phase, limit, order)
                check(section, i, phase, limit, order, rows)
                idx = {
                    "site": site,
                    "window": i,
                    "phase": phase,
                    "gated": limit,
                    "order": order,
                }
                windows.append({**idx, **stat})
                ticks.extend({**idx, **r} for r in rows)
            for limit, order, scheme in itertools.product(
                (1, 0), ORDERS, ("vary", "constant")
            ):
                g = [
                    r
                    for r in windows
                    if r["site"] == site
                    and r["gated"] == limit
                    and r["order"] == order
                    and (r["phase"] == 4) == (scheme == "constant")
                ]
                assert len(g) == n * (4 if scheme == "vary" else 1)
                delay = np.array([r["first"] for r in g])
                slack = np.array([r["bound"] for r in g]) - delay
                rec = {
                    "site": site,
                    "gated": limit,
                    "order": order,
                    "service": scheme,
                    "windows": n,
                    "schedules": len(g),
                    "censored": int(sum(delay == 16)),
                    "breach": int(sum(slack < 0)),
                    "over4": sum(r["premise"] > 0 for r in g),
                    "median_first": np.median(delay),
                    "max_first": max(delay),
                    "median_slack": np.median(slack),
                    "max_slack": max(slack),
                    "coarse_slack": np.median(13 - delay),
                }
                summary.append(rec)
                if order == "forward" and scheme == "vary":
                    print(rec)
    for stem, table in [
        ("inputs", meta),
        ("summary", summary),
        ("windows", windows),
        ("ticks", ticks),
    ]:
        save(out / (stem + ".csv"), table)
    print(meta)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    trial()
    if len(sys.argv) > 1:
        run(Path(sys.argv[1]))
