"""Derive the warm and cold service traces directly from laser beams."""

import csv
import itertools
import json
import math
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def split(scan):
    stream = iter(scan)
    k, r = divmod(len(scan), 32)
    return [
        math.floor(
            20
            * min(
                (x for x in itertools.islice(stream, k + (j < r)) if 0 < x < 8),
                default=8,
            )
        )
        for j in range(32)
    ]


def scores(view):
    return {
        i: next((j for j in range(60) if (view[i] - j) ** 2 < 25), 60)
        for i in range(13, 19)
    } | {-1: 0}


def steer(bins):
    q = scores(bins)
    return min(q, key=lambda j: (-q[j], abs(j - 15.5), j)) if max(q.values()) else -1


def check(traces, cold, site, i, phase, section, burst, mode):
    sv = [(6, 9, 7, 10)[(t + phase) % 4] for t in range(16)]
    view = dict(enumerate(section[0]))
    stored = view.copy()
    held = steer(view)
    start = {}
    issued = -1
    loss = misses = changes = 0
    first = None
    rotation = itertools.cycle(reversed(range(32)) if i % 2 else range(32))
    for tick, beams in enumerate(section):
        cap = sv[tick]
        if tick:
            indices = list(itertools.islice(rotation, 4))
            if burst and tick == 4:
                indices = range(32)
            view.update({k: beams[k] for k in indices})
        fresh = steer(beams)
        if not burst and mode == "retain":
            vals = [k for k in range(32) if start.get(k) != view[k]]
            start.update({k: view[k] for k in vals[:cap]})
            if start == view:
                issued = steer(start)
            key = (site, i, phase, tick)
            assert cold.pop(key) == (int(start == view), issued, fresh), key
        if not tick:
            continue
        waiting = sorted(dict(view.items() - stored.items()))
        work = {k: view[k] for k in waiting[:cap]}
        ok = (stored | work) == view
        if ok or mode == "retain":
            stored.update(work)
        if ok:
            held = steer(view)
        if not burst or tick < 4:
            assert ok
        if tick >= 4 and ok and first is None:
            first = tick - 4
        if first is not None:
            assert ok
        clear = scores(beams)
        regret = max(clear.values()) - clear[held]
        row = next(traces)
        assert row == list(
            map(
                str,
                [
                    site,
                    i,
                    phase,
                    burst,
                    mode,
                    tick,
                    cap,
                    len(waiting),
                    int(ok),
                    held,
                    fresh,
                    regret,
                ],
            )
        ), row
        misses += not ok
        changes += held != fresh
        loss += regret
    bound = next(j for j in range(12) if sum(sv[4 : 5 + j]) >= 32 + 4 * j)
    if mode == "retain":
        assert first is not None and first <= bound <= 7
    assert misses == (12 if first is None else first)
    return misses, loss, changes, first is None


def main(out):
    with (ROOT / "study/volume_results/decision_cost/commands.csv").open() as f:
        cold = {
            (r["site"], int(r["window"]), int(r["phase"]), int(r["tick"])): tuple(
                int(r[k]) for k in ("sent", "issued", "fresh")
            )
            for r in csv.DictReader(f)
            if r["width"] == "4" and r["mode"] == "commit"
        }
    assert len(cold) == 4800
    gate = True
    with (
        (out / "ticks.csv").open(newline="") as f,
        zipfile.ZipFile(ROOT / "data/planner/2dslam.zip") as z,
    ):
        traces = csv.reader(f)
        assert next(traces) == [
            "site",
            "window",
            "phase",
            "burst",
            "mode",
            "t",
            "capacity",
            "dirty",
            "sent",
            "issued",
            "fresh",
            "loss",
        ]
        for site, n in [("fr079", 59), ("intel", 11), ("mit", 5)]:
            scans = [
                split(s["range_readings"])
                for s in json.loads(z.read(site + "/test.json"))["scans"]
            ]
            assert len(scans) // 16 == n
            sham = []
            pairs = []
            for i, phase, burst in itertools.product(range(n), range(4), range(2)):
                a, b = [
                    check(
                        traces,
                        cold,
                        site,
                        i,
                        phase,
                        scans[16 * i : 16 * i + 16],
                        burst,
                        mode,
                    )
                    for mode in ("retain", "rollback")
                ]
                if burst:
                    pairs.append((a, b))
                else:
                    assert a == b and not a[0]
                    sham.append(a[1])
            print(site, "pairs", len(pairs), "sham loss", sum(sham))
            for k, name in enumerate(
                ["misses", "loss bins", "direction changes", "censored"]
            ):
                x, y = zip(*[(u[k], v[k]) for u, v in pairs])
                diff = [a - b for a, b in zip(x, y)]
                print(
                    name,
                    sum(x),
                    sum(y),
                    "better/tie/worse",
                    sum(d < 0 for d in diff),
                    diff.count(0),
                    sum(d > 0 for d in diff),
                    "range",
                    min(diff),
                    max(diff),
                    "max",
                    max(x),
                    max(y),
                )
                if k < 2:
                    gate &= sum(diff) < 0
        assert not cold and next(traces, None) is None
    print("18,000 warm and 4,800 cold demands verified. Joint benefit:", gate)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
