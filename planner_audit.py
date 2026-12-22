import csv
import hashlib
import itertools
import math
import struct

import numpy as np
from scipy.ndimage import binary_dilation
from scipy.sparse import diags
from scipy.sparse.csgraph import dijkstra

from planner_data import ROOT, SITES, W
from planner_run import OUT, save

N = W * W
Y, X = np.mgrid[-4:5, -4:5]
DISC = (X * X + Y * Y) <= 16


def snapshots(site):
    with (ROOT / (site + ".bin")).open("rb") as f:
        while header := f.read(8):
            first, n = struct.unpack("<II", header)
            frames = []
            for _ in range(n):
                src, dst = struct.unpack("<II", f.read(8))
                z = np.frombuffer(f.read(N), np.uint8).reshape(W, W)
                frames.append((src, dst, z))
            yield first, frames


def shortest(blocked, src, dst):
    a = ~blocked.ravel()
    if not a[src] or not a[dst]:
        return -1
    x = a[:-1] & a[1:]
    y = a[:-W] & a[W:]
    graph = diags([x, y], [1, W], shape=(N, N), dtype=np.float64, format="csr")
    cost = dijkstra(graph, directed=False, indices=src, unweighted=True)[dst]
    return -1 if not np.isfinite(cost) else int(cost)


def optimal(states, requests):
    # At each requested epoch, refresh to this snapshot or retain the last word.
    m = len(states)
    dp = np.full((m + 1, len(states[0])), 32767, dtype=np.int32)
    dp[0] = 0
    for i, (word, mask) in enumerate(zip(states, requests)):
        active = mask != 0
        best = dp[: i + 1].min(0) + 1
        dp[0, active] = 32767
        if i:
            incompatible = ((states[:i] ^ word) & mask) != 0
            dp[1 : i + 1][incompatible] = 32767
        dp[i + 1, active] = best[active]
    return int(dp.min(0).sum())


def check_dp():
    for digits in itertools.product(range(4), repeat=4):
        for schedule in ((1, 2, 1, 3), (1, 0, 2, 2), (2, 1, 3, 1)):
            feasible = []
            for take in itertools.product(range(2), repeat=4):
                last = None
                for word, mask, b in zip(digits, schedule, take):
                    if b:
                        if not mask:
                            break
                        last = word
                    if mask and (last is None or (last ^ word) & mask):
                        break
                else:
                    feasible.append(sum(take))
            assert optimal(
                np.array(digits)[:, None], np.array(schedule)[:, None]
            ) == min(feasible)


def audit(site):
    rows = []
    windows = []
    for first, frames in snapshots(site):
        maps = []
        costs = []
        dirty = []
        insert = []
        delete = []
        old = np.zeros((W, W), np.uint8)
        for src, dst, z in frames:
            blocked = binary_dilation(z, DISC, border_value=1)
            costs.append(shortest(blocked, src, dst))
            maps.append(np.packbits(blocked, axis=None, bitorder="little").view("<u4"))
            insert.append(binary_dilation(z > old, DISC).ravel())
            delete.append(binary_dilation(z < old, DISC).ravel())
            old = z
            dirty.append((insert[-1] | delete[-1]).reshape(-1, 32).any(1))
        states = np.stack(maps)
        for alg in ("astar", "dijkstra"):
            stem = ROOT / f"{site}_{first}_{alg}"
            raw = np.fromfile(stem.with_suffix(".trace"), "<u4")
            ends = np.flatnonzero(raw == 2**32 - 1)
            assert len(ends) == len(frames) and ends[-1] == len(raw) - 1
            assert np.array_equal(np.fromfile(stem.with_suffix(".cost"), "<i4"), costs)
            known = np.zeros(N, bool)
            result = np.zeros(N, bool)
            live = np.zeros(N // 32, bool)
            masks = []
            for i, end in enumerate(ends):
                q = raw[0 if not i else ends[i - 1] + 1 : end]
                p = q & 65535
                truth = np.unpackbits(states[i].view("u1"), bitorder="little").astype(
                    bool
                )
                assert np.array_equal(truth[p], q >> 16)
                asked = np.zeros(N, bool)
                asked[p] = True
                mask = np.packbits(asked, bitorder="little").view("<u4")
                masks.append(mask)
                active = mask != 0
                live[dirty[i]] = False
                rebuild = active & ~live
                live |= active
                known[delete[i]] = False
                result[insert[i]] = True
                known[insert[i]] = True
                misses = (asked & ~known).reshape(-1, 32).any(1)
                full = misses.repeat(32)
                result[full] = truth[full]
                known[full] = True
                assert np.array_equal(result[asked], truth[asked])
                rows.append(
                    {
                        "site": site,
                        "first": first,
                        "epoch": i,
                        "planner": alg,
                        "cost": costs[i],
                        "queries": len(q),
                        "unique": asked.sum(),
                        "reset": active.sum(),
                        "keep": rebuild.sum(),
                        "repair": misses.sum(),
                        "sha256": hashlib.sha256(q.tobytes()).hexdigest(),
                    }
                )
            masks = np.stack(masks)
            whole = optimal(
                states, np.where(masks != 0, np.uint32(4294967295), np.uint32(0))
            )
            demand = optimal(states, masks)
            assert demand <= whole
            windows.append(
                {
                    "site": site,
                    "first": first,
                    "planner": alg,
                    "epochs": len(frames),
                    "demand": demand,
                    "whole": whole,
                }
            )
    return rows, windows


def run(out, sites=SITES, source=OUT):
    check_dp()
    rows = []
    windows = []
    with (source / "runs.csv").open() as f:
        ref = {
            (r["site"], int(r["first"]), r["planner"], r["mode"]): r
            for r in csv.DictReader(f)
            if r["rep"] == "1"
        }
    for site in sites:
        a, b = audit(site)
        rows.extend(a)
        windows.extend(b)
        for window in b:
            group = [
                r
                for r in a
                if r["first"] == window["first"] and r["planner"] == window["planner"]
            ]
            for policy in ["reset", "keep"]:
                r = ref[site, window["first"], window["planner"], policy]
                assert sum(int(v[policy]) for v in group) == int(r["build"])
                assert sum(int(v["queries"]) for v in group) == int(r["q"])
                assert sum(v["cost"] >= 0 for v in group) == int(r["solved"])
                assert sum(max(0, v["cost"]) for v in group) == int(r["cost"])
            assert window["whole"] <= sum(int(v["keep"]) for v in group)
        for alg in ["astar", "dijkstra"]:
            print(
                site,
                alg,
                "n/q/unique/reset/keep/repair/full/demand",
                sum(r["planner"] == alg for r in a),
                *[
                    sum(int(r[k]) for r in data if r["planner"] == alg)
                    for data, keys in [
                        (a, ["queries", "unique", "reset", "keep", "repair"]),
                        (b, ["whole", "demand"]),
                    ]
                    for k in keys
                ],
                flush=True,
            )
    save(out / "epochs.csv", rows)
    save(out / "oracle.csv", windows)
    if sites == SITES:
        with (source / "summary.csv").open() as f:
            totals = {
                (r["site"], r["planner"], r["mode"]): r for r in csv.DictReader(f)
            }
        contrasts = []
        for alg in ["astar", "dijkstra"]:
            for mode in [
                "scan",
                "bits",
                "memo",
                "counts",
                "eager",
                "keep",
                "gate",
                "tiny",
            ]:
                logratios = [
                    math.log(
                        float(totals[s, alg, mode]["median_ms"])
                        / float(totals[s, alg, "reset"]["median_ms"])
                    )
                    for s in SITES[1:]
                ]
                n = sum(x != 0 for x in logratios)
                w = sum(x < 0 for x in logratios)
                p = min(
                    1, sum(math.comb(n, j) for j in range(min(w, n - w) + 1)) * 2 / 2**n
                )
                contrasts.append(
                    {
                        "planner": alg,
                        "mode": mode,
                        "ratio": math.exp(sum(logratios) / len(logratios)),
                        "wins": w,
                        "sign_p": p,
                    }
                )
        save(out / "ratios.csv", contrasts)
        print((out / "ratios.csv").read_text())


if __name__ == "__main__":
    run(OUT)
