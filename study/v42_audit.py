"""Reconstruct V42 from raw beams without importing the scorer or V34 code."""

import csv
import hashlib
import itertools
import json
import math
import struct
import sys
import zipfile
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

from planner_data import HASH, ROOT

V34 = Path("volume_results/v34")
SITES = {"fr079": 59, "intel": 11, "mit": 5}
QUERY = range(13, 19)


def records(path):
    with path.open(newline="") as f:
        yield from csv.DictReader(f)


def split(beams):
    size, extra = divmod(len(beams), 32)
    stream = iter(beams)
    bins = []
    for i in range(32):
        group = itertools.islice(stream, size + (i < extra))
        nearest = min((x for x in group if 0 < x < 8), default=8)
        bins.append(math.floor(20 * nearest))
    return bins


def decision(bins):
    length = {i: max(0, min(60, bins[i] - 4)) for i in QUERY}
    winner = min(QUERY, key=lambda i: (-length[i], abs(15.5 - i), i))
    best = length[winner]
    return winner if best else -1, best == 60, list(length.values()).count(best) > 1


@cache
def surface(code):
    field = bytearray([25] * 161)
    if code < 160:
        for offset in range(-4, 5):
            if 0 <= code + offset <= 160:
                field[code + offset] = offset**2
    return bytes(field)


@cache
def distance(a, b):
    return sum(abs(i - j) for i, j in zip(surface(a), surface(b), strict=True))


def measure(t, sectors, stamps, observed, scan):
    ages = [t - stamps[i] for i in sectors]
    return {
        "sectors": len(ages),
        "age": sum(ages),
        "peak": max(ages),
        "stale": sum(a > 0 for a in ages),
        "changed": sum(observed[i] != scan[i] for i in sectors),
        "bin_l1": sum(abs(observed[i] - scan[i]) for i in sectors),
        "cell_l1": sum(distance(observed[i], scan[i]) for i in sectors),
        "capped": sum(surface(scan[i]).count(25) for i in sectors),
    }


def verify(key, scans, old):
    site, window, phase, policy, width = key
    local = policy == "local"
    scope = QUERY if local else range(32)
    order = itertools.cycle(reversed(range(32)) if window % 2 else range(32))
    observed, stamps, stored = {}, {}, {}
    received = []
    action = -1
    s = Counter(bound=-1, demand=16, hold_peak=0)
    for t, scan in enumerate(scans):
        b = 8 if phase == 4 else [6, 9, 7, 10][(phase + t) % 4]
        s["capacity"] += b
        if policy == "commit" and s["bound"] == -1 and s["capacity"] - 32 >= t * width:
            s["bound"] = t
        take = scope if not t or local else itertools.islice(order, width)
        edits = 0
        for i in take:
            edits += observed.get(i) != scan[i]
            observed[i], stamps[i] = scan[i], t
        needed = [i for i in scope if local or stored.get(i) != observed[i]]
        work = {i: observed[i] for i in needed[:b]}
        s["attempted"] += len(work)
        s["busy"] += len(work) == b
        ready = stored | work == observed
        if policy == "rollback" and not ready:
            work.clear()
        s["committed"] += len(work)
        stored.update(work)
        if width in (4, 32):
            r = old[site, window, phase, policy, width, t]
            assert (
                b,
                edits,
                len(needed),
                sum(1 << i for i in work),
                int(not ready),
            ) == tuple(
                int(r[k]) for k in ("capacity", "edits", "dirty", "commits", "late")
            ), (key, t)
            if ready:
                image = b"".join(surface(stored[i]) for i in scope)
                assert hashlib.sha256(image).hexdigest() == r["digest"]
        target, sat, tie = decision(scan)
        s["saturated"] += sat
        s["ties"] += tie
        s["proposed_diff"] += decision(observed)[0] != target
        s["misses"] += not ready
        if ready:
            received.append(t)
            action = decision(stored)[0]
            kind = "delivered"
        elif received:
            kind = "held"
            s["hold_peak"] = max(s["hold_peak"], t - received[-1])
        else:
            kind = "cold"
        s["held"] += kind == "held"
        s["cold"] += kind == "cold"
        s["issued_diff"] += action != target
        s["unsat_diff"] += action != target and not sat
        for state in ("held", "cold", "delivered"):
            s[state + "_diff"] += state == kind and action != target
        q = measure(t, QUERY, stamps, observed, scan)
        for prefix, metrics in [
            ("query_", q),
            ("sent_", q),
            ("map_", measure(t, scope, stamps, observed, scan)),
        ]:
            for k, value in metrics.items():
                name = prefix + k
                if prefix == "sent_" and not ready:
                    value = 0
                if k == "peak":
                    s[name] = max(s[name], value)
                else:
                    s[name] += value
    s["first"] = received[0] if received else 16
    s["censored"] = int(not received)
    assert s["bound"] == -1 or s["first"] <= s["bound"]
    return s


def compare(row, expected, key):
    assert set(row) == set(expected), (key, set(row) ^ set(expected))
    for k, v in expected.items():
        assert int(row[k]) == v, (key, k, row[k], v)


def audit(out):
    source = ROOT / "2dslam.zip"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == HASH["2dslam"]
    fingerprints = {r["site"]: r["hash"] for r in records(V34 / "inputs.csv")}
    old = {
        (
            r["site"],
            int(r["window"]),
            int(r["phase"]),
            "commit" if r["order"] == "forward" else "rollback",
            4 if r["gated"] == "1" else 32,
            int(r["tick"]),
        ): r
        for r in records(V34 / "ticks.csv")
        if r["order"] != "reverse"
    }
    assert len(old) == 24000
    windows = {}
    for r in records(out / "windows.csv"):
        key = (
            r.pop("site"),
            int(r.pop("window")),
            int(r.pop("phase")),
            r.pop("policy"),
            int(r.pop("width")),
        )
        assert key not in windows
        windows[key] = r
    totals = defaultdict(Counter)
    with zipfile.ZipFile(source) as z:
        for site, n in SITES.items():
            scans = [
                split(x["range_readings"])
                for x in json.loads(z.read(site + "/test.json"))["scans"]
            ]
            raw = b"".join(struct.pack("<32h", *x) for x in scans)
            assert (
                len(scans) // 16 == n
                and hashlib.sha256(raw).hexdigest() == fingerprints[site]
            )
            for i, phase in itertools.product(range(n), range(5)):
                for policy, widths in {
                    "local": [6],
                    "commit": [1, 2, 4, 6, 8, 16, 32],
                    "rollback": [4, 32],
                }.items():
                    for width in widths:
                        key = site, i, phase, policy, width
                        stats = verify(key, scans[16 * i : 16 * i + 16], old)
                        compare(windows.pop(key), stats, key)
                        stats["bounded"] = int(stats.pop("bound") >= 0)
                        stats.pop("first")
                        stats["schedules"] = 1
                        for label in ("all", site):
                            acc = totals[
                                label,
                                "constant" if phase == 4 else "vary",
                                policy,
                                width,
                            ]
                            for name, v in stats.items():
                                acc[name] = (
                                    max(acc[name], v)
                                    if name.endswith("peak")
                                    else acc[name] + v
                                )
    assert not windows and len(totals) == 80
    for r in records(out / "summary.csv"):
        key = r.pop("site"), r.pop("service"), r.pop("policy"), int(r.pop("width"))
        compare(r, totals.pop(key), key)
    assert not totals
    print("Verified 60,000 decisions, 24,000 shared V34 ticks and 80 summaries.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit(Path(sys.argv[1]))
