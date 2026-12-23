import csv
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def render(out):
    with (out / "reach_summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    with (out / "reach_mixture.csv").open() as f:
        mix = list(csv.DictReader(f))
    mpl.rcParams.update(
        {
            "svg.hashsalt": "agm-ur-2026",
            "font.size": 9,
            "text.color": "#16344a",
            "axes.labelcolor": "#16344a",
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    fig, axes = plt.subplots(
        1, 2, figsize=(7.8, 2.5), sharey=True, layout="constrained"
    )
    for ax, name, title, color in zip(
        axes,
        ["uniform", "mask"],
        ["Image-wide centres", "Centres inside selected masks"],
        ["#007664", "#b8592a"],
    ):
        m = next(r for r in mix if r["workload"] == name)
        curve = {r["law"]: float(r["delta"]) for r in rows if r["workload"] == name}
        x = np.linspace(0, 1, 101)
        y = 1000 * (curve["near"] * x + curve["far"] * (1 - x))
        ax.axvspan(
            100 * float(m["low"]), 100 * float(m["high"]), color=color, alpha=0.12
        )
        ax.axhline(0, lw=0.9, c="#78909c")
        ax.plot(x * 100, y, color=color, lw=2)
        ax.scatter(100 * float(m["threshold"]), 0, color=color, s=22, zorder=3)
        ax.text(
            100 * float(m["threshold"]) + 2,
            1.4,
            format(float(m["threshold"]), ".1%"),
            color=color,
            fontweight="bold",
        )
        ax.set(
            xlim=(0, 100),
            ylim=(-21, 9),
            xlabel="Near-surface share (%)",
            title=title,
            xticks=[0, 25, 50, 75, 100],
        )
        ax.grid(axis="y", alpha=0.14)
    axes[0].set_ylabel("Extra reads per 1,000 probes")
    fig.savefig(out / "mixture.svg", metadata={"Date": None})
    plt.close(fig)

    with (out / "offset.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if float(r["floor"]) >= 0]
    x = np.array([float(r["floor"]) * 100 for r in rows])
    z = np.array([int(r["zeros"]) for r in rows])
    scale = 1000 / 12288
    fig, ax = plt.subplots(figsize=(7.4, 2.3), layout="constrained")
    ax.axhline(0, lw=0.8, c="#78909c")
    ax.axvline(0.5, ls=":", c="#78909c")
    for name, color, label in [
        ("point10", "#007664", "Geometric bins"),
        ("point_near", "#b8592a", "Short-range bins"),
    ]:
        ax.plot(
            x,
            (z - np.array([int(r[name]) for r in rows])) * scale,
            "o-",
            ms=3,
            color=color,
            label=label,
        )
    ax.set(
        xlim=(0, 10),
        xticks=np.arange(11),
        xlabel="Minimum magnitude of relative offset (%)",
        ylabel="Extra reads per 1,000 probes",
    )
    ax.legend(frameon=False, loc="lower right")
    fig.savefig(out / "offset.svg", metadata={"Date": None})
    plt.close(fig)


    for name in ("offset.svg", "mixture.svg"):
        path = out / name
        path.write_text("\n".join(line.rstrip() for line in path.read_text(encoding="utf8").splitlines()) + "\n", encoding="utf8", newline="\n")

if __name__ == "__main__":
    render(Path("robot_results"))
