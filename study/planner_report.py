import csv
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import binary_dilation

from planner_audit import DISC, snapshots
from planner_data import ROOT
from planner_external import SITES
from planner_price import ALL, PRICES, intervals, savings, solve
from planner_run import OUT, save
from planner_runtime import SITES as RUNTIME


def read(name):
    with (OUT / name).open() as f:
        return list(csv.DictReader(f))


def coupling(out):
    rows = []
    for site in ALL + RUNTIME + SITES:
        for first, frames in snapshots(site):
            before = np.zeros((256, 256), np.uint8)
            flips = []
            dirty = []
            for _, _, z in frames:
                d = z != before
                before = z
                flips.append(d.sum())
                dirty.append(binary_dilation(d, DISC).reshape(-1, 32).any(1))
            flips = np.array(flips)
            dirty = np.stack(dirty)
            for alg in ("astar", "dijkstra"):
                raw = np.fromfile(ROOT / f"{site}_{first}_{alg}.trace", "<u4")
                ends = np.flatnonzero(raw == 2**32 - 1)
                active = np.zeros_like(dirty)
                start = 0
                for t, end in enumerate(ends):
                    active[t, (raw[start:end] & 65535) // 32] = True
                    start = end + 1
                assert start == len(raw) and len(ends) == len(frames)
                c = intervals(active, dirty)
                adj = np.r_[0, np.diag(c, 1)]
                base = int(active.sum())
                long = int(c.sum() - adj.sum())
                n = len(frames)
                touch = np.array([c[:j, j:].sum() for j in range(n)])
                for p in PRICES:
                    fees = flips * p

                    def score(a, c=c, fees=fees):
                        return int(savings(c, a) * 64 - fees[a].sum())

                    opt = solve(c, fees)
                    local = adj * 64 >= fees
                    local[0] = False
                    # Adjacent-only decisions deliberately see current requests. They are not a causal baseline.
                    gain = score(opt)
                    loss = gain - score(local)
                    assert (opt[1:] >= local[1:]).all() and not np.any(
                        opt & (touch * 64 < fees)
                    )
                    missed = int(np.triu(c, 2).sum() - savings(np.triu(c, 2), local))
                    assert 0 <= loss <= 64 * missed <= 64 * long
                    # Ignoring non-adjacent rewards decomposes prediction loss into per-boundary mistakes.
                    pred = np.zeros(n, bool)
                    smooth = 0.5
                    for i in range(1, n):
                        prior = active[i - 1].sum()
                        pred[i] = smooth * prior * 64 >= fees[i]
                        smooth = (smooth + adj[i] / max(1, prior)) / 2
                    regret = gain - score(pred)
                    margin = np.abs(adj * 64 - fees)[pred != local].sum()
                    bridges = np.triu(c, 2)
                    for policy in (
                        pred,
                        local,
                        opt,
                        np.zeros(n, bool),
                        np.arange(n) > 0,
                    ):
                        penalty = np.abs(adj * 64 - fees)[policy != local].sum()
                        kept = savings(bridges, policy)
                        upper = penalty + 64 * (long - kept)
                        assert upper - 64 * missed <= gain - score(policy) <= upper
                    off = np.diff(ends, prepend=-1) <= 3
                    after = sum(
                        c[i, j]
                        for i, j in zip(*np.nonzero(np.triu(c, 2)))
                        if off[i + 1 : j].any()
                    )
                    rows.append(
                        {
                            "site": site,
                            "first": first,
                            "planner": alg,
                            "price": p / 64,
                            "reset": base,
                            "all_reuse": int(c.sum()),
                            "bridges": long,
                            "oracle": base - gain / 64,
                            "local": base - score(local) / 64,
                            "loss": loss / 64,
                            "extra_kept": int((opt & ~local).sum()),
                            "ambiguous": int(((touch * 64 >= fees) & ~local)[1:].sum()),
                            "bound": missed,
                            "short_gap_bridges": int(after),
                            "margin": margin / 64,
                            "full_history_regret": regret / 64,
                        }
                    )
    save(out / "coupling.csv", rows)
    for alg in ("astar", "dijkstra"):
        g = [r for r in rows if r["planner"] == alg]
        print(
            alg,
            len(g),
            sum(x["loss"] > 0 for x in g),
            sum(x["loss"] > 0 and x["price"] == 1 for x in g),
            max(g, key=lambda x: x["loss"]),
        )
        u = [r for r in g if r["price"] == 1]
        print(
            "bridges by task",
            [
                (k, sum(x[k] for x in u))
                for k in ["all_reuse", "bridges", "short_gap_bridges"]
            ],
        )
    for x in rows:
        if (
            x["site"] == "mit_unknown"
            and x["first"] == 98
            and x["planner"] == "dijkstra"
            and x["price"] == 1 / 64
        ):
            print("outlier", x)
    for site in [
        "fr079",
        "mit",
        "ipblab",
        "fr079_long",
        "ipblab_long",
        "fr079_runtime",
        "ipblab_runtime",
        "sena",
        "reverse",
    ]:
        g = [x for x in rows if x["site"] == site and x["planner"] == "astar"]
        a = [x for x in g if x["price"] == 1]
        print(
            site,
            [
                sum(x[k] for x in a)
                for k in [
                    "reset",
                    "all_reuse",
                    "bridges",
                    "oracle",
                    "local",
                    "loss",
                    "extra_kept",
                    "ambiguous",
                ]
            ],
            max(sum(x["loss"] for x in g if x["price"] == p / 64) for p in PRICES),
        )
    print(
        "coupling",
        len(rows),
        sum(x["loss"] > 0 for x in rows),
        max(x["loss"] for x in rows),
    )
    print("worst", max(rows, key=lambda x: x["loss"]))
    for file in ["epochs.csv", "runtime/epochs.csv", "external/epochs.csv"]:
        data = read(file)
        for s in dict.fromkeys(x["site"] for x in data):
            g = [x for x in data if x["site"] == s and x["planner"] == "astar"]
            print(
                s,
                len(g),
                sum(int(x["cost"]) == 0 for x in g),
                sum(int(x["cost"]) < 0 for x in g),
                sum(int(x["queries"]) for x in g),
            )


def plot(out):
    mpl.rcParams.update(
        {
            "font.size": 9,
            "axes.spines.right": False,
            "axes.spines.top": False,
            "svg.hashsalt": "memory",
            "text.color": "#16344a",
            "axes.labelcolor": "#16344a",
            "axes.edgecolor": "#8da0a8",
        }
    )
    green = "#007664"
    red = "#ad4827"
    blue = "#245383"
    fig, ax = plt.subplots(1, 2, figsize=(7.8, 2.6), layout="constrained", sharey=True)
    labels = ["Freiburg", "MIT", "IPBLab", "SENA"]
    ys = np.arange(4)[::-1]
    rs = []
    ts = []
    lo = []
    hi = []
    for site in ["fr079", "mit", "ipblab", "sena"]:
        s = site == "sena"
        a, b = ("pull", "epoch") if s else ("keep", "reset")
        r = {
            x["mode"]: x
            for x in read(("external/" if s else "") + "summary.csv")
            if x["planner"] == "astar" and x["site"] == site
        }

        def ratio(k, l, r=r, a=a, b=b):
            return float(r[a][k]) / float(r[b][l])

        rs.append(ratio("build", "build"))
        ts.append(ratio("median_ms", "median_ms"))
        lo.append(ratio("min_ms", "max_ms"))
        hi.append(ratio("max_ms", "min_ms"))
    for j, (title, values) in enumerate(
        [
            ("a   Builds relative to reset", rs),
            ("b   Elapsed time relative to reset", ts),
        ]
    ):
        z = ax[j]
        z.set_title(title, loc="left", fontsize=10, weight="bold")
        z.axvline(1, color="#899ba5", ls="--", lw=1)
        z.axhline(0.5, color="#c4d1d6", lw=0.9)
        z.set_yticks(ys, labels)
        z.set_ylim(-0.6, 3.6)
        z.set_xlim((0.75, 1.98) if j else (0, 1.1))
        z.grid(axis="x", alpha=0.16)
        for i, v in enumerate(values):
            col = red if v > 1 else green
            if j:
                z.hlines(ys[i], lo[i], hi[i], color=col, lw=1.4)
            else:
                z.hlines(ys[i], 0, v, color=col, lw=2)
            z.scatter(
                v, ys[i], color=col, s=31, marker="D" if i == 3 else "o", zorder=4
            )
            z.text(
                (hi[i] if j else v) + 0.052, ys[i], f"{v:.2f}", va="center", fontsize=9
            )
    fig.savefig(out / "builds.svg", metadata={"Date": None})
    plt.close(fig)
    fig, ax = plt.subplots(1, 2, figsize=(7.8, 2.75), layout="constrained", sharey=True)
    for z, site, name in zip(
        ax,
        ["fr079_long", "ipblab_long"],
        ["a   Freiburg, long windows", "b   IPBLab, long windows"],
    ):
        g = [
            r
            for r in read("price/costs.csv")
            if r["planner"] == "astar" and r["site"] == site
        ]
        for arm, col, marker in [
            ("oracle", green, "o"),
            ("history", blue, "x"),
            ("prior", red, "+"),
        ]:
            y = [
                100 * (1 - float(r[arm]) / min(float(r["keep"]), float(r["reset"])))
                for r in g
            ]
            z.plot(
                range(7),
                y,
                lw=1.5 if arm == "oracle" else 0.85,
                ls="-" if arm == "oracle" else ":",
                marker=marker,
                markersize=5,
                color=col,
                label=arm,
                markerfacecolor="white",
            )
        z.axhline(0, lw=0.7, color="#73878e")
        z.set_xticks(range(7), ["0", "1/64", "1/16", "1/4", "1", "4", "16"])
        z.set_title(name, loc="left", fontsize=10, weight="bold")
        z.set_xlabel("Charge per changed cell (builds)")
        z.grid(axis="y", alpha=0.15)
    ax[0].set_ylabel("Gain vs better fixed rule (%)")
    ax[1].legend(frameon=False, loc="upper right", fontsize=8)
    fig.savefig(out / "price.svg", metadata={"Date": None})
    for name in ("builds.svg", "price.svg"):
        svg = out / name
        lines = svg.read_bytes().splitlines()
        svg.write_bytes(b"\n".join(line.rstrip() for line in lines) + b"\n")
    plt.close(fig)


if __name__ == "__main__":
    target = Path("planner_analysis")
    target.mkdir(exist_ok=True)
    coupling(target)
    plot(target)
