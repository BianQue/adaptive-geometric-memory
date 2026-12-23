"""Draw paired contrasts and diagnostic distributions from archived rows."""

import csv
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("volume_results")
INK = "#16344a"
SEA = "#007664"
RUST = "#bb512d"
mpl.rcParams.update(
    {
        "font.size": 9,
        "font.family": "DejaVu Sans",
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.edgecolor": "#aac0c8",
        "svg.hashsalt": "gm32",
        "svg.fonttype": "path",
    }
)


def read(folder, name="summary"):
    with (ROOT / folder / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def finish(fig, name):
    fig.savefig(
        ROOT / (name + ".svg"),
        metadata={"Date": None},
        bbox_inches="tight",
        pad_inches=0.05,
    )
    plt.close(fig)
    path = ROOT / (name + ".svg")
    lines = path.read_text(encoding="utf8").splitlines()
    path.write_text(
        "\n".join(line.rstrip() for line in lines) + "\n", encoding="utf8", newline="\n"
    )


def contrasts():
    a, b = read("transition", "tests"), read("commit", "tests")
    rows = [(a[2], 1), (a[0], -1), (b[0], 1), (b[1], 1)]
    fig, ax = plt.subplots(figsize=(6.5, 1.78))
    ax.axvline(0, color="#90a9ad", lw=1)
    for i, (r, k) in enumerate(rows):
        ax.plot(
            [100 * k * float(r[v]) for v in ("lo", "hi")],
            [i, i],
            lw=2,
            color=SEA if i in (1, 2) else RUST,
        )
        ax.scatter(100 * k * float(r["mean"]), i, color=INK, s=25, zorder=3)
        ax.text(93, i, f"{100 * k * float(r['mean']):+.2f}", va="center", fontsize=8)
    ax.set(
        yticks=range(4),
        yticklabels=[
            "Direct omission   V7",
            "Edit, commit   V7",
            "Edit, commit   V11",
            "Edit, roll back   V11",
        ],
        ylim=(3.48, -0.48),
        xlim=(-21, 114),
        xticks=range(-20, 91, 20),
        xlabel="Clustered minus spaced contact (percentage points)",
    )
    ax.tick_params(axis="y", length=0)
    finish(fig, "schedule_reversal")


def timing():
    fig, axs = plt.subplots(1, 2, figsize=(7, 2.3), sharey=True)
    for ax, key, label in zip(
        axs,
        ["control_pairs", "voxel_service"],
        ["A    Reset histories (V30)", "B    Incremental map (V32)"],
        strict=True,
    ):
        rows = read(key, "ticks")
        x = np.geomspace(0.04, 140, 48)
        if key == "control_pairs":
            gs = [
                [r for r in rows if r["mode"] == "whole" and r["changed"] == c]
                for c in ("0", "1")
            ]
        else:
            gs = [
                [r for r in rows if r["mode"] == m] for m in ("paired", "incremental")
            ]
        for g, col, field, name in zip(
            [*gs, gs[0]],
            [SEA, RUST, INK],
            ["ns", "ns", "budget"],
            ["Exterior current", "Exterior previous", "Recorded interval"],
            strict=True,
        ):
            v = np.array([int(r[field]) / 1e6 for r in g])
            assert min(v) > x[0] and max(v) < x[-1]
            ax.stairs(
                np.histogram(v, x)[0] * 100 / len(g), x, color=col, lw=1.4, label=name
            )
        ax.set(
            xscale="log",
            xlim=(0.06, 115),
            xlabel="Time (ms, log scale)",
            xticks=[0.1, 1, 10, 100],
            xticklabels=["0.1", "1", "10", "100"],
        )
        ax.set_title(label, loc="left", color=INK, fontsize=10, fontweight="bold")
        ax.grid(axis="y", alpha=0.16)
    axs[0].set_ylabel("Calls per bin (%)")
    axs[0].legend(loc="upper left", frameon=False, fontsize=7.5)
    finish(fig, "histories")


def changes():
    fig, ax = plt.subplots(figsize=(6.65, 2.22))
    ax.axvline(0, color="#90a9ad", lw=1)
    rows = [
        r
        for r in read("motion_learn", "tests")
        if r["endpoint"] == "placed" and r["vs"] == "velocity"
    ] + [
        r
        for r in read("motion_prefix", "tests")
        if r["endpoint"] == "placed" and r["vs"] == "frozen" and r["case"] != "matched"
    ]
    rows = rows[:2] + [rows[i] for i in [2, 4, 3, 5]]
    for i, r in enumerate(rows):
        ax.plot(
            [float(r[k]) * 100 for k in ("lo", "hi")],
            [i, i],
            color=[SEA, RUST, INK][i // 2],
            lw=2,
        )
        ax.scatter(float(r["mean"]) * 100, i, c=INK, s=21, zorder=3)
    ax.set(
        yticks=range(6),
        yticklabels=[
            "AR vs velocity, A",
            "AR vs velocity, B",
            "Continue vs freeze, A",
            "Continue vs freeze, B",
            "Sham-adjusted, A",
            "Sham-adjusted, B",
        ],
        ylim=(5.5, -0.5),
        xlim=(-40, 35),
        xlabel="Placement difference (percentage points)",
    )
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", alpha=0.15)
    finish(fig, "update_effect")


if __name__ == "__main__":
    contrasts()
    timing()
    changes()
