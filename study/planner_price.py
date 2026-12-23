import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation

from planner_audit import DISC, audit, snapshots
from planner_data import ROOT, SITES, prepare
from planner_run import OUT, measure, save

PRICES = (0, 1, 4, 16, 64, 256, 1024)
LONG = ["fr079_long", "ipblab_long"]
ALL = SITES + [s + "_" + v for v in ["home", "unknown"] for s in SITES[1:]] + LONG


def intervals(active, dirty):
    n = len(active)
    last = np.full(active.shape[1], -1)
    counts = np.zeros((n, n), np.int64)
    for t in range(n):
        last[dirty[t]] = -1
        previous = last[active[t]]
        counts[:, t] = np.bincount(previous[previous >= 0], minlength=n)
        last[active[t]] = t
    return counts


def savings(counts, keep):
    generation = np.cumsum(~keep)
    return int(counts[generation[:, None] == generation].sum())


def solve(counts, fees):
    n = len(fees)
    gain = counts[::-1].cumsum(0)[::-1].cumsum(1) * 64
    charge = np.cumsum(fees)
    score = np.zeros(n + 1, dtype=np.int64)
    start = np.zeros(n + 1, int)
    for t in range(n):
        options = score[: t + 1] + gain[: t + 1, t] - (charge[t] - charge[: t + 1])
        k = options.argmax()
        start[t + 1] = k
        score[t + 1] = options[k]
    keep = np.ones(n, bool)
    end = n
    while end:
        end = start[end]
        keep[end] = False
    assert 64 * savings(counts, keep) - fees[keep].sum() == score[n]
    return keep


def check():
    rng = np.random.default_rng(37492)
    for n in range(2, 10):
        for _ in range(5):
            active = rng.random((n, 19)) < 0.4
            dirty = rng.random((n, 19)) < 0.14
            counts = intervals(active, dirty)
            fees = rng.integers(1, 120, size=n)
            best = 0
            for bits in range(1 << (n - 1)):
                keep = (bits << 1) & (1 << np.arange(n)) != 0
                live = np.zeros(19, bool)
                saved = 0
                for t in range(n):
                    live &= keep[t] & ~dirty[t]
                    saved += (live & active[t]).sum()
                    live |= active[t]
                assert saved == savings(counts, keep)
                best = max(best, 64 * saved - fees[keep].sum())
            opt = solve(counts, fees)
            assert 64 * savings(counts, opt) - fees[opt].sum() == best


def episode(site, first, frames, alg):
    raw = np.fromfile(ROOT / f"{site}_{first}_{alg}.trace", "<u4")
    ends = np.flatnonzero(raw == 2**32 - 1)
    n = len(frames)
    assert n == len(ends)
    active = np.zeros((n, 2048), bool)
    dirty = np.zeros_like(active)
    flips = np.zeros(n, np.int64)
    old = np.zeros_like(frames[0][-1])
    for t, (_, _, z) in enumerate(frames):
        q = raw[ends[t - 1] + 1 if t else 0 : ends[t]]
        active[t, (q & 65535) // 32] = True
        delta = z != old
        old = z
        flips[t] = delta.sum()
        dirty[t] = binary_dilation(delta, DISC).reshape(-1, 32).any(1)
    counts = intervals(active, dirty)
    base = int(active.sum())
    prior = np.zeros(n)
    history = np.zeros(n)
    rho = 0.5
    for t in range(1, n):
        prior[t] = active[t - 1].sum()
        history[t] = rho * prior[t]
        rho = 0.5 * rho + 0.5 * (active[t] & active[t - 1] & ~dirty[t]).sum() / max(
            prior[t], 1
        )
    out = []
    previous = np.ones(n, bool)
    for price in PRICES:
        fees = price * flips
        opt = solve(counts, fees)
        assert not (opt & ~previous).any()
        previous = opt
        choices = {
            "oracle": opt,
            "reset": np.zeros(n, bool),
            "keep": np.ones(n, bool),
            "gate32": flips <= 32,
            "prior": prior * 64 >= fees,
            "history": history * 64 >= fees,
        }
        for name, mask in choices.items():
            mask[0] = False
            builds = base - savings(counts, mask)
            cost = 64 * builds + int(fees[mask].sum())
            if name == "oracle":
                floor = cost
            assert cost >= floor
            out.append(
                {
                    "site": site,
                    "first": first,
                    "planner": alg,
                    "epochs": n,
                    "price": price / 64,
                    "policy": name,
                    "builds": builds,
                    "kept": int(mask.sum()),
                    "flips": int(flips[mask].sum()),
                    "cost": cost / 64,
                    "regret": (cost - floor) / 64,
                    "mask": "".join("1" if b else "0" for b in mask),
                }
            )
    return out


def run(out, source=OUT):
    out.mkdir(parents=True, exist_ok=True)
    check()
    for s in LONG:
        prepare(s.split("_")[0], "long")
    measure(out, 1, LONG)
    longrows = []
    reference = {}
    with (source / "follow/epochs.csv").open() as f:
        src = list(csv.DictReader(f))
    for s in LONG:
        a, _ = audit(s)
        longrows.extend(a)
    save(out / "long.csv", longrows)
    for x in src + longrows:
        v = reference.setdefault((x["site"], int(x["first"]), x["planner"]), [0, 0])
        v[0] += int(x["reset"])
        v[1] += int(x["keep"])
    results = []
    for s in ALL:
        for first, frames in snapshots(s):
            for alg in ["astar", "dijkstra"]:
                rows = episode(s, first, frames, alg)
                results.extend(rows)
                assert reference[s, first, alg] == [rows[i]["builds"] for i in (1, 2)]
    save(out / "frontier.csv", results)
    report = []
    for site in ALL:
        for alg in ["astar", "dijkstra"]:
            data = [r for r in results if r["site"] == site and r["planner"] == alg]
            for p in PRICES:
                g = [r for r in data if r["price"] == p / 64]
                costs = {
                    m: sum(r["cost"] for r in g if r["policy"] == m)
                    for m in ["oracle", "keep", "reset", "history", "prior", "gate32"]
                }
                report.append(
                    {
                        "site": site,
                        "planner": alg,
                        "price": p / 64,
                        **costs,
                        "room": 1
                        - costs["oracle"] / min(costs["keep"], costs["reset"]),
                    }
                )
    save(out / "costs.csv", report)
    for s in SITES[1:] + LONG:
        a = [r for r in report if r["site"] == s and r["planner"] == "astar"]
        print(s, "max room", max(r["room"] for r in a), "unit", a[4])
    print(
        "long",
        [
            (s, sum(r["site"] == s and r["planner"] == "astar" for r in longrows))
            for s in LONG
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("rerun/planner/price"))
    run(parser.parse_args().out)
