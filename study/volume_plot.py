import csv
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt


def plot(root):
    with (root / "shift/tests.csv").open() as f:
        data = {(r["case"], r["vs_mode"], r["endpoint"]): r for r in csv.DictReader(f)}
    mpl.rcParams.update(
        {
            "svg.hashsalt": "shelf",
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.edgecolor": "#82979e",
            "text.color": "#16344a",
            "axes.labelcolor": "#16344a",
        }
    )
    fig, axes = plt.subplots(
        1, 2, figsize=(7.6, 2.8), layout="constrained", sharey=True
    )
    for ax, key, title in zip(
        axes,
        ["placed", "hit"],
        ["a   Placement difference (pp)", "b   Contact difference (pp)"],
        strict=True,
    ):
        ax.set_title(title, loc="left", weight="bold", fontsize=10)
        ax.axvline(0, color="#8b9ba6", lw=1)
        ax.set_xlim(-100, 100)
        ax.set_xticks([-100, -50, 0, 50, 100])
        ax.set_yticks([2, 1, 0], ["Matched", "Speed change", "Random clock"])
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", alpha=0.12)
        for j, (m, color, shape) in enumerate(
            zip(
                ["static", "snapshot", "16"],
                ["#007664", "#a04c22", "#445782"],
                ["o", "s", "D"],
                strict=True,
            )
        ):
            for i, case in enumerate(["jitter", "speed", "matched"]):
                r = data[case, m, key]
                lo, x, hi = (float(r[n]) * 100 for n in ["lo", "mean", "hi"])
                ax.errorbar(
                    x,
                    i + 0.21 * (1 - j),
                    xerr=[[x - lo], [hi - x]],
                    fmt=shape,
                    ms=4,
                    color=color,
                    capsize=2,
                    label=["Static", "Snapshot", "Fixed 16"][j] if i == 0 else None,
                )
        ax.set_ylim(-0.5, 2.5)
    axes[0].legend(ncol=3, loc="upper left", bbox_to_anchor=(0, -0.15), frameon=False)
    fig.savefig(root / "clock_shift.svg", metadata={"Date": None})
    plt.close(fig)
    output = root / "clock_shift.svg"
    output.write_text(
        "\n".join(line.rstrip() for line in output.read_text().splitlines()) + "\n",
        newline="\n",
    )


if __name__ == "__main__":
    plot(Path("volume_results"))
