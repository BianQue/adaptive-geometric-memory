import csv
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation

from planner_audit import DISC, audit, snapshots
from planner_data import ROOT, prepare
from planner_price import intervals, savings, solve
from planner_run import measure, save, summarize

SITES = ["intel_runtime", "fr079_runtime", "ipblab_runtime"]
MODES = ["simple", "flush", "retain", "prior", "history"]


def replay(site, first, frames, alg, modes=MODES):
    stem = ROOT / f"{site}_{first}_{alg}"
    with stem.with_suffix(".actions").open() as f:
        items = list(
            csv.DictReader(
                f,
                fieldnames=[
                    "site",
                    "first",
                    "planner",
                    "epoch",
                    "mode",
                    "flips",
                    "previous",
                    "rho",
                    "retain",
                    "unique",
                    "reused",
                    "builds",
                ],
            )
        )
    raw = np.fromfile(stem.with_suffix(".trace"), "<u4")
    ends = np.flatnonzero(raw == 2**32 - 1)
    active = np.zeros((len(frames), 2048), bool)
    dirty = np.zeros_like(active)
    flips = np.zeros(len(frames), np.int64)
    before = np.zeros_like(frames[0][-1])
    for i, (_, _, z) in enumerate(frames):
        delta = z != before
        before = z
        dirty[i] = binary_dilation(delta, DISC).reshape(-1, 32).any(1)
        flips[i] = delta.sum()
        active[i, (raw[ends[i - 1] + 1 if i else 0 : ends[i]] & 65535) // 32] = True
    counts = intervals(active, dirty)
    oracle = solve(counts, 64 * flips)
    best = int(active.sum() - savings(counts, oracle) + flips[oracle].sum())
    assert len(items) == len(frames) * len(modes)
    results = []
    for mode in modes:
        if mode in ("epoch", "push", "pull"):
            continue
        rho = 0.5
        live = set()
        prior = set()
        kept = []
        builds = 0
        rows = [r for r in items if r["mode"] == mode]
        for i, r in enumerate(rows):
            assert (r["site"], int(r["first"]), r["planner"], int(r["epoch"])) == (
                site,
                first,
                alg,
                i,
            )
            decision = bool(
                i
                and (
                    mode == "retain"
                    or mode == "prior"
                    and len(prior) >= flips[i]
                    or mode == "history"
                    and rho * len(prior) >= flips[i]
                )
            )
            assert (
                int(r["flips"]),
                float(r["rho"]),
                int(r["previous"]),
                int(r["retain"]),
            ) == (flips[i], rho, len(prior), decision)
            kept.append(decision)
            invalid = set(np.flatnonzero(dirty[i])) if decision else set()
            live = live - invalid if decision else set()
            asked = set(np.flatnonzero(active[i]))
            miss = len(asked - live)
            builds += miss
            live |= asked
            observed = len((prior & asked) - invalid)
            assert (int(r["unique"]), int(r["reused"]), int(r["builds"])) == (
                0 if mode == "simple" else len(asked),
                observed,
                miss,
            )
            if mode != "simple":
                if i:
                    rho = (rho + observed / len(prior)) / 2
                prior = asked
        assert builds == active.sum() - savings(counts, np.array(kept))
        cost = int(builds + flips[kept].sum())
        assert cost >= best
        results.append(
            {
                "site": site,
                "first": first,
                "planner": alg,
                "mode": mode,
                "epochs": len(frames),
                "kept": sum(kept),
                "builds": builds,
                "cost": cost,
                "oracle": best,
                "regret": cost - best,
            }
        )
    return items, results


def run(out, reps=7):
    out.mkdir(exist_ok=True, parents=True)
    for s in SITES:
        prepare(s.split("_")[0], "runtime")
    rows = measure(out, reps, SITES, "runtime")
    summarize(rows, out, 11)
    epochs = []
    actions = []
    schedules = []
    for s in SITES:
        a, _ = audit(s)
        epochs.extend(a)
        for first, frames in snapshots(s):
            for alg in ["astar", "dijkstra"]:
                items, choices = replay(s, first, frames, alg)
                actions.extend(items)
                schedules.extend(choices)
                for c in choices:
                    g = [
                        r
                        for r in rows
                        if r["site"] == s
                        and int(r["first"]) == first
                        and r["mode"] == c["mode"]
                        and r["planner"] == alg
                    ]
                    assert len(g) == reps and all(
                        int(r["build"]) == c["builds"] for r in g
                    )
    save(out / "epochs.csv", epochs)
    save(out / "actions.csv", actions)
    save(out / "schedules.csv", schedules)
    print((out / "summary.csv").read_text())


if __name__ == "__main__":
    run(Path("rerun/planner/runtime"))
