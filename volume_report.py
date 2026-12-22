import csv
import gzip
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from planner_run import save

ROOT = Path("volume_results")


def read(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def contrasts(out):
    rows = read("dynamics/episodes.csv")
    values = []
    for u, fb in [
        (0, "brake"),
        (100, "brake"),
        (100, "coast"),
        (130, "brake"),
        (130, "coast"),
        (1000, "brake"),
    ]:
        for p in range(1, 6):
            d = {"us": u, "fallback": fb, "pass": p}
            for m in ["cache", "rebuild"]:
                g = [
                    r
                    for r in rows
                    if int(r["us"]) == u
                    and int(r["rep"]) == p
                    and r["method"] == m
                    and r["fallback"] == fb
                ]
                assert len({x["seed"] for x in g}) == len(g) == 24
                for k in ["goal", "contact"]:
                    d[m + "_" + k] = sum(int(x[k]) for x in g)
            d["gain"] = (d["cache_goal"] - d["rebuild_goal"]) / 24
            values.append(d)
    save(out / "passes.csv", values)
    for f in ["brake", "coast"]:
        g = [r["gain"] for r in values if r["us"] == 100 and r["fallback"] == f]
        print(f, g)
    rows = read("transition/trials.csv")

    def contact(case, mode):
        g = [r for r in rows if r["case"] == case and r["mode"] == mode]
        assert [int(r["seed"]) for r in g] == list(range(8800, 8992))
        return np.array([int(r["contact"]) for r in g])

    a = contact("spaced", "cache") - contact("burst", "cache")
    b = contact("spaced", "drop") - contact("burst", "drop")
    z = a - b
    lo, hi = np.percentile(
        np.random.default_rng(944).choice(z, (10000, len(z))).mean(1), [2.5, 97.5]
    )
    save(out / "interaction.csv", [{"n": len(z), "mean": z.mean(), "lo": lo, "hi": hi}])
    print("descriptive interaction", z.mean(), lo, hi)


def figure(out):
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    mpl.rcParams.update(
        {
            "svg.hashsalt": "three-d",
            "font.size": 9,
            "axes.spines.right": False,
            "axes.spines.top": False,
            "axes.edgecolor": "#82979e",
            "text.color": "#16344a",
            "axes.labelcolor": "#16344a",
        }
    )
    rows = {(r["case"], r["mode"]): r for r in read("transition/summary.csv")}
    fig, axes = plt.subplots(1, 2, figsize=(7.7, 2.65), layout="constrained")
    colors = ["#9b452b", "#006960", "#41618b"]
    for j, (field, title) in enumerate(
        [("late", "a   Commands withheld"), ("contact", "b   Runs with contact")]
    ):
        ax = axes[j]
        ax.set_title(title, loc="left", weight="bold", fontsize=10)
        ax.set_xticks([0, 1], ["Clustered", "Spaced"])
        ax.set_xlim(-0.3, 1.3)
        ax.set_ylim(0, 2450 if not j else 38)
        ax.grid(axis="y", alpha=0.17)
        for m, label, color, marker in zip(
            ["drop", "cache", "roi"],
            ["Direct omission", "Full plane", "Query envelope"],
            colors,
            ["o", "s", "D"],
            strict=True,
        ):
            y = [int(rows[k, m][field]) for k in ("burst", "spaced")]
            ax.plot(
                [0, 1],
                y,
                marker=marker,
                color=color,
                linewidth=1.6,
                label=label,
                markersize=5,
            )
            for i, value in enumerate(y):
                dy = (
                    0
                    if field == "late"
                    else (
                        5
                        if m == "roi" and not i
                        else -5
                        if m == "cache" and not i
                        else -4
                        if m == "roi"
                        else 3
                    )
                )
                ax.annotate(
                    str(value),
                    (i, value),
                    xytext=((8 if i else -8), dy),
                    textcoords="offset points",
                    ha="left" if i else "right",
                    va="center",
                    color=color,
                    fontsize=8,
                )
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="outside lower center",
        ncol=3,
        frameon=False,
        fontsize=8,
    )
    p = out / "delivery.svg"
    fig.savefig(p, metadata={"Date": None})
    plt.close(fig)
    p.write_bytes(b"\n".join(x.rstrip() for x in p.read_bytes().splitlines()) + b"\n")


def audit(out):
    import volume_bridge
    import volume_depth
    import volume_roi
    import volume_stats
    import volume_transition

    for folder, field in [(ROOT, "hashes"), (ROOT / "dynamics", "sha256")]:
        for filename, digest in json.loads((folder / "verified.json").read_text())[
            field
        ].items():
            assert (
                hashlib.sha256((folder / filename).read_bytes()).hexdigest() == digest
            ), filename
    volume_stats.analyze(ROOT, out)
    for s, mod in [
        ("transition", volume_transition),
        ("bridge", volume_bridge),
        ("depth", volume_depth),
        ("roi", volume_roi),
    ]:
        p = out / s
        p.mkdir()
        src = ROOT / s
        if s == "transition":
            mod.summarize(src, p)
        else:
            mod.summarize(src / ("trial.csv" if s == "bridge" else "runs.csv"), p)
    volume_roi.reveal()
    followup_audit(out)
    contrasts(out)
    for p in out.rglob("*.csv"):
        ref = ROOT / p.relative_to(out)
        assert p.read_bytes() == ref.read_bytes(), ref
    old = (ROOT / "tests.csv").read_bytes().replace(b"decision_ms", b"decision_ns")
    assert (
        hashlib.sha256(old).hexdigest()
        == "aa56d121f9f26493b2ba995e79c3f887fd8d3fb9f3c83d6f0ed15b7d3353c1a5"
    )
    print("Verified stored summaries, original metric digest and delayed reveal")


def followup_audit(out):
    import volume_camera
    import volume_clock_check
    import volume_commit
    import volume_conditions
    import volume_delayed
    import volume_empty
    import volume_evidence
    import volume_fan
    import volume_frontier
    import volume_gantry
    import volume_gantry_verify
    import volume_history
    import volume_intervention
    import volume_partial
    import volume_reopen
    import volume_repair
    import volume_select
    import volume_shift
    import volume_sweep
    import volume_unseen
    import volume_versions

    volume_clock_check.summarize(ROOT / "clock", out / "latency")
    volume_clock_check.exposure(ROOT / "transition", out / "latency")
    volume_repair.repair_check()
    for name, mod in [
        ("repair", volume_repair),
        ("fan", volume_fan),
        ("commit", volume_commit),
        ("partial", volume_partial),
        ("versions", volume_versions),
        ("camera", volume_camera),
        ("empty", volume_empty),
        ("gantry", volume_gantry),
        ("sweep", volume_sweep),
        ("history", volume_history),
        ("reopen", volume_reopen),
        ("evidence", volume_evidence),
        ("delayed", volume_delayed),
        ("shift", volume_shift),
        ("intervention", volume_intervention),
        ("selection", volume_select),
        ("unseen", volume_unseen),
    ]:
        dest = out / name
        dest.mkdir()
        mod.summary(ROOT / name, dest)
    import volume_divergence

    volume_divergence.paired(ROOT, out / "divergence")
    volume_frontier.check(ROOT / "commit", out / "commit")
    volume_conditions.check(out / "conditions")
    volume_gantry_verify.audit(ROOT / "gantry", out / "gantry")
    for p in out.rglob("*.csv"):
        if p.parent.name in {
            "repair",
            "fan",
            "commit",
            "partial",
            "versions",
            "camera",
            "conditions",
            "gantry",
            "sweep",
            "history",
            "reopen",
            "evidence",
            "delayed",
            "shift",
            "intervention",
            "selection",
            "unseen",
            "divergence",
            "empty",
            "latency",
        }:
            assert p.read_bytes() == (ROOT / p.relative_to(out)).read_bytes(), p
    print("Verified V8–V25 archived tables, refresh masks and version accounting")


def compare_evidence(original, actual):
    import csv

    def without_time(path):
        with path.open() as f:
            return [
                {k: v for k, v in r.items() if k != "ns"} for r in csv.DictReader(f)
            ]

    assert {p.name for p in original.iterdir()} == {p.name for p in actual.iterdir()}
    for path in original.iterdir():
        other = actual / path.name
        if path.suffix == ".csv":
            assert without_time(path) == without_time(other), path
        elif path.suffix == ".gz":
            assert gzip.decompress(path.read_bytes()) == gzip.decompress(
                other.read_bytes()
            )
        else:
            assert path.name == "host.txt"


def replay_new(out):
    import volume_camera
    import volume_clock_check
    import volume_commit
    import volume_delayed
    import volume_empty
    import volume_evidence
    import volume_gantry
    import volume_gantry_verify
    import volume_history
    import volume_intervention
    import volume_partial
    import volume_reopen
    import volume_select
    import volume_shift
    import volume_sweep
    import volume_unseen

    volume_clock_check.replay(ROOT / "clock")
    for name in (
        "commit",
        "partial",
        "versions",
        "camera",
        "empty",
        "gantry",
        "sweep",
        "history",
        "reopen",
        "evidence",
        "delayed",
        "shift",
        "intervention",
        "selection",
        "unseen",
    ):
        dest = out / ("rerun-" + name)
        if name == "commit":
            volume_commit.run(dest)
        elif name == "camera":
            volume_camera.run(dest)
        elif name == "empty":
            volume_empty.run(dest)
        elif name == "gantry":
            volume_gantry.run(dest)
            volume_gantry_verify.audit(dest, dest)
        elif name == "sweep":
            volume_sweep.run(dest)
        elif name == "history":
            volume_history.run(dest)
        elif name == "reopen":
            volume_reopen.run(dest)
        elif name == "evidence":
            volume_evidence.run(dest)
            compare_evidence(ROOT / name, dest)
            continue
        elif name == "delayed":
            volume_delayed.run(dest)
        elif name == "shift":
            volume_shift.run(dest)
        elif name == "intervention":
            volume_intervention.run(dest)
        elif name == "selection":
            volume_select.run(dest)
        elif name == "unseen":
            volume_unseen.run(dest)
        else:
            volume_partial.run(dest, versions=name == "versions")
        for p in dest.iterdir():
            archived = ROOT / name / p.name
            if p.suffix == ".gz":
                assert gzip.decompress(p.read_bytes()) == gzip.decompress(
                    archived.read_bytes()
                ), p
            else:
                assert p.read_bytes() == archived.read_bytes(), p
    print("Checked V8 delivery replay and regenerated V11–25 deterministic records")


def replay(out):
    import volume_bridge
    import volume_delivery
    import volume_dynamics
    import volume_dynamics_verify
    import volume_transition
    import volume_verify

    volume_verify.verify(ROOT, out / "v1")
    volume_dynamics_verify.verify(ROOT / "dynamics", out / "dynamics")
    target = out / "delivery"
    target.mkdir()
    model = volume_dynamics.scene()
    volume_delivery.swap(model, ROOT / "dynamics", target)
    volume_delivery.spacing(model, target)
    volume_bridge.run(out / "bridge")
    volume_transition.run(out / "transition")
    for folder in ["v1", "dynamics", "delivery", "bridge", "transition"]:
        for p in (out / folder).glob("*"):
            ref = (ROOT if folder == "v1" else ROOT / folder) / p.name
            if p.suffix == ".gz":
                assert gzip.decompress(p.read_bytes()) == gzip.decompress(
                    ref.read_bytes()
                )
            elif p.suffix == ".json":
                assert json.loads(p.read_text()) == json.loads(ref.read_text())
            else:
                assert p.read_bytes() == ref.read_bytes(), ref
    print("Verified archive replay including deterministic MuJoCo interventions")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if "--figures" in sys.argv:
        contrasts(ROOT)
        figure(ROOT)
    else:
        work = Path(tempfile.mkdtemp(prefix="volume-", dir="rerun"))
        if "--followup" in sys.argv:
            followup_audit(work)
        else:
            audit(work)
        if "--full" in sys.argv:
            if "--followup" not in sys.argv:
                replay(work)
            replay_new(work)
