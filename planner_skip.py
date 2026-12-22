import struct
import tempfile
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation

from planner_audit import DISC, audit, snapshots
from planner_data import ROOT, frames
from planner_external import sena
from planner_price import PRICES, intervals, savings, solve
from planner_run import measure, save


def diagnose(site, first, seq, alg):
    raw = np.fromfile(ROOT / f"{site}_{first}_{alg}.trace", "<u4")
    ends = np.flatnonzero(raw == 2**32 - 1)
    n = len(seq)
    assert n == len(ends) == 13
    active = np.zeros((n, 2048), bool)
    dirty = np.zeros_like(active)
    flips = np.zeros(n, np.int64)
    old = np.zeros((256, 256), np.uint8)
    for i, (_, _, z) in enumerate(seq):
        q = raw[ends[i - 1] + 1 if i else 0 : ends[i]]
        active[i, (q & 65535) // 32] = True
        delta = z != old
        flips[i] = delta.sum()
        old = z
        dirty[i] = binary_dilation(delta, DISC).reshape(-1, 32).any(1)
    for skip in [False, True]:
        a = active.copy()
        if skip:
            a[6] = False
        c = intervals(a, dirty)
        adj = np.r_[0, np.diag(c, 1)]
        for p in PRICES:
            fees = p * flips
            masks = {
                "oracle": solve(c, fees),
                "local": adj * 64 >= fees,
                "keep": np.ones(n, bool),
                "reset": np.zeros(n, bool),
            }
            for name in ["history", "carry"]:
                m = np.zeros(n, bool)
                rho = 0.5
                last = 0
                for t in range(1, n):
                    prior = int(a[last].sum())
                    m[t] = prior * rho * 64 >= fees[t]
                    if name == "carry" and not a[t].any():
                        continue
                    clean = a[t] & a[last] & ~dirty[last + 1 : t + 1].any(0)
                    rho = (rho + clean.sum() / max(1, prior)) * 0.5
                    last = t
                masks[name] = m
            costs = {}
            diagnostics = {}
            for name, decision in masks.items():
                decision[0] = False
                live = np.zeros(2048, bool)
                builds = 0
                for t in range(n):
                    live &= decision[t] & ~dirty[t]
                    builds += (a[t] & ~live).sum()
                    live |= a[t]
                assert builds == a.sum() - savings(c, decision)
                costs[name] = float(builds + fees[decision].sum() / 64)
                if name in ("carry", "local", "oracle"):
                    diagnostics[name + "_kept"] = int(decision.sum())
                    diagnostics[name + "_builds"] = int(builds)
                    diagnostics[name + "_bridges"] = int(
                        savings(np.triu(c, 2), decision)
                    )
            assert min(costs.values()) == costs["oracle"]
            for name, decision in masks.items():
                margin = np.abs(adj * 64 - fees)[decision != masks["local"]].sum() / 64
                kept = savings(np.triu(c, 2), decision)
                assert (
                    margin + diagnostics["local_bridges"] - kept
                    <= costs[name] - costs["oracle"]
                    <= margin + c.sum() - adj.sum() - kept
                )
            assert costs["local"] - costs["oracle"] <= c.sum() - adj.sum()
            if not skip:
                assert costs["carry"] == costs["history"]
            yield {
                "site": site,
                "first": first,
                "planner": alg,
                "skip": int(skip),
                "price": p / 64,
                "bridges": int(c.sum() - adj.sum()),
                **costs,
                **diagnostics,
            }


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    data = sena()
    with (ROOT / "matched.bin").open("wb") as f:
        for i in range(0, 220, 20):
            d = (*(a[i : i + 20][::-1] for a in data[:3]), data[3])
            a = list(frames(d, 0))
            f.write(struct.pack("<II", i, len(a)))
            for x, y, z in a:
                f.write(struct.pack("<II", x, y))
                f.write(z.tobytes())
    with tempfile.TemporaryDirectory() as tmp:
        measure(Path(tmp), 1, ["matched"], "external")
    save(out / "matched.csv", audit("matched")[0])
    rows = [
        r
        for site in ["sena", "matched"]
        for first, seq in snapshots(site)
        for alg in ["astar", "dijkstra"]
        for r in diagnose(site, first, seq, alg)
    ]
    save(out / "skip.csv", rows)
    summary = []
    for s in ["sena", "matched"]:
        for alg in ["astar", "dijkstra"]:
            for p in PRICES:
                r = {"site": s, "planner": alg, "price": p / 64}
                for skip in (0, 1):
                    g = [
                        x
                        for x in rows
                        if x["site"] == s
                        and x["planner"] == alg
                        and x["skip"] == skip
                        and x["price"] == p / 64
                    ]
                    assert len(g) == 11
                    for k in ("local", "history", "carry", "keep", "reset"):
                        r[k + str(skip)] = sum(x[k] - x["oracle"] for x in g)
                summary.append(r)
                if p == 1:
                    print(r)
    save(out / "skip_summary.csv", summary)


if __name__ == "__main__":
    run(Path("rerun/p6"))
