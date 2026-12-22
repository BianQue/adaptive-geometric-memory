"""Render the two V41 scales from the same paired intervals."""

import csv
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt


def plot():
    mpl.rcParams.update(
        {
            "svg.hashsalt": "v41",
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "text.color": "#16344a",
            "xtick.color": "#16344a",
            "ytick.color": "#16344a",
        }
    )
    with Path("volume_results/v41/effects.csv").open() as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["family"] == "reservoir" and r["contrast"] == "interaction"
        ]
    fig, axes = plt.subplots(1, 2, figsize=(8, 2.02), layout="constrained")
    for ax, keys, heading, limits, ticks in zip(
        axes,
        [("mm", "lo", "hi"), ("relative_pp", "rel_lo", "rel_hi")],
        ["Absolute gain minus sham (mm)", "Relative gain minus sham (pp)"],
        [(-40, 55), (-7, 36)],
        [[-30, 0, 30, 50], [0, 10, 20, 30]],
    ):
        ax.axvline(0, color="#8ca0ac", lw=1)
        ax.set_xlim(*limits)
        ax.set_ylim(-0.5, 1.65)
        ax.set_yticks([1, 0], ["Slow", "Fast"])
        ax.set_xticks(ticks)
        ax.tick_params(length=0, pad=5)
        for row, y, color in zip(rows, [1, 0], ["#007664", "#a24518"]):
            m, l, h = [float(row[k]) for k in keys]
            ax.hlines(y, l, h, color=color, lw=2.6)
            ax.plot(m, y, "o", color=color, ms=7)
            ax.text(m, y + 0.17, f"{m:+.1f}", ha="center", color=color, weight="bold")
        ax.set_title(heading, size=11, weight="bold", loc="left", pad=4)
    fig.savefig("volume_results/scale_effect.svg", metadata={"Date": None})
    plt.close(fig)
    path = Path("volume_results/scale_effect.svg")
    lines = path.read_text(encoding="utf8").splitlines()
    path.write_text(
        "".join(line.rstrip() + "\n" for line in lines), encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    plot()
