import collections
import csv
from pathlib import Path

import matplotlib as mpl
import numpy as np

mpl.use("Agg")
import matplotlib.pyplot as plt

from workload_run import write

ROOT = Path("workload_results")


def read(name):
    with (ROOT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def report(dest):
    groups = collections.defaultdict(list)
    for r in read("precision"):
        if r["task"] == "change":
            groups[r["family"], r["scene"], r["pair"]].append(r)
    families = sorted({key[0] for key in groups})
    values = []
    for fam in families:
        rows = [g for key, g in groups.items() if key[0] == fam]
        per_pair = np.array(
            [
                [
                    next(int(r["reads"]) for r in g if r["arm"] == "cell6"),
                    next(int(r["reads"]) for r in g if int(r["selected"])),
                    min(int(r["reads"]) for r in g),
                ]
                for g in rows
            ]
        )
        base, selected, minimum = per_pair.mean(axis=0) / 512
        values.append(
            {"family": fam, "base": base, "selector": selected, "hindsight": minimum}
        )
    write(dest / "ceiling.csv", values)
    print(
        "family means",
        np.mean(
            [[r[k] for k in ["base", "selector", "hindsight"]] for r in values], axis=0
        ),
    )
    plt.rcParams.update(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "depth-cut",
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#c9d6da",
            "text.color": "#153447",
            "axes.labelcolor": "#153447",
            "xtick.color": "#153447",
            "ytick.color": "#153447",
        }
    )
    fig, (a, b) = plt.subplots(
        1, 2, figsize=(9.1, 3.45), gridspec_kw={"width_ratios": [1, 1.2]}
    )
    data = read("summary")
    for j, model in enumerate(["cell", "mean", "wrong", "planes"]):
        totals = [
            next(
                int(r["events"]) / int(r["n"]) * 1000
                for r in data
                if r["domain"] == "Bonn"
                and r["endpoint"] == "reads"
                and r["model"] == model
                and r["law"] == law
            )
            for law in ["track", "shift", "planes"]
        ]
        a.barh(
            np.arange(3) + (j - 1.5) * 0.184,
            totals,
            height=0.155,
            label=["Cell quantiles", "Track fit", "Uniform fit", "Plane fit"][j],
            color=["#97a9b4", "#017d76", "#cb8049", "#394c89"][j],
        )
    a.set_yticks(range(3), ["Track", "Uniform", "Planes"])
    a.invert_yaxis()
    a.set_xlabel("Tile reads per 1,000 queries")
    a.legend(
        loc="upper center",
        bbox_to_anchor=(0.46, -0.19),
        ncols=2,
        frameon=False,
        fontsize=8,
    )
    a.set_title(
        "A   Matched and shifted queries", loc="left", weight="bold", fontsize=10
    )
    yy = np.arange(len(values))
    base = np.array([r["base"] for r in values])
    sel = np.array([r["selector"] for r in values])
    h = np.array([r["hindsight"] for r in values])
    s = (base - sel) * 1000
    upper = (base - h) * 1000
    b.hlines(yy, s, upper, color="#9daeb6", lw=1.6)
    b.scatter(upper, yy, color="#fff", edgecolors="#c06b34", s=31, label="Hindsight")
    b.scatter(s, yy, color="#017d76", s=22, label="Validation")
    b.set_yticks(
        yy,
        [
            "Balloon",
            "Balloon tracking",
            "Crowd",
            "Box kidnapping",
            "Move (clear)",
            "Move (occluding)",
            "Person tracking",
            "Place (clear)",
            "Remove (clear)",
            "Synchronous",
        ],
    )
    b.axvline(0, color="#647b87", lw=0.8)
    b.invert_yaxis()
    b.set_xlabel("Reads saved per 1,000 vs 6/4")
    b.legend(
        loc="upper center",
        bbox_to_anchor=(0.46, -0.19),
        ncols=2,
        frameon=False,
        fontsize=8,
    )
    b.set_title("B   Change queries by family", loc="left", weight="bold", fontsize=10)
    fig.subplots_adjust(left=0.08, right=0.98, wspace=0.72, bottom=0.29, top=0.87)
    fig.savefig(dest / "workloads.svg", metadata={"Date": None})
    plt.close(fig)
    graphic = dest / "workloads.svg"
    lines = graphic.read_text(encoding="utf8").splitlines()
    graphic.write_bytes(
        ("\n".join(line.rstrip() for line in lines) + "\n").encode("utf8")
    )


if __name__ == "__main__":
    report(ROOT)
