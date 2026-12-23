"""Recompute the papers' headline comparisons from the archived observations."""

import csv
from math import isclose
from pathlib import Path
from statistics import fmean, median


def _index(path, *columns):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[c] for c in columns)
            if key in rows:
                raise ValueError(f"{path}: duplicate {key}")
            rows[key] = row
    return rows


def _expect(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected}, got {actual}")


def _near(label, actual, expected):
    if not isclose(actual, expected, rel_tol=0, abs_tol=1e-10):
        raise ValueError(f"{label}: expected {expected}, got {actual}")


def _inference(folder):
    episodes = _index(folder / "episodes.csv", "block", "case", "seed")
    blocks = _index(folder / "blocks.csv", "block")
    _expect("V50 episodes", len(episodes), 20 * 5 * 64)
    _expect("V50 blocks", len(blocks), 20)
    # Change in nearest's gain over latest relative to sham, in mm.
    targets = {
        "slow": (-2.79355927718, 20),
        "fast": (-3.93322560667, 20),
        "half_slow": (0.85951400999, 6),
        "half_fast": (-3.38684418619, 20),
    }
    changes = {case: [] for case in targets}
    gains = {case: [] for case in ("sham", *targets)}
    for b in range(20):
        block = blocks[str(b),]
        for case, values in gains.items():
            rows = [
                episodes[str(b), case, str(510000 + 100 * b + i)] for i in range(64)
            ]
            gain = fmean(float(r["latest"]) - float(r["nearest"]) for r in rows)
            _near(f"V50 block {b} G_{case}", gain, float(block[f"G_{case}"]))
            values.append(gain)
        for case in targets:
            change = gains[case][b] - gains["sham"][b]
            _near(f"V50 block {b} D_{case}", change, float(block[f"D_{case}"]))
            changes[case].append(change)
    _expect("V50 sham wins", sum(g > 0 for g in gains["sham"]), 14)
    for case in ("slow", "fast"):
        _expect(f"V50 {case} losses", sum(g < 0 for g in gains[case]), 20)
    findings = []
    for case, (target, falls) in targets.items():
        avg = fmean(changes[case])
        count = sum(d < 0 for d in changes[case])
        _near(f"V50 {case} mean", avg, target)
        _expect(f"V50 {case} declines", count, falls)
        findings.append(f"{case.replace('_', ' ')} {avg:+.2f} mm ({count}/20 declines)")
    print("V50 retrieval gain vs. sham: " + ", ".join(findings))


def _layers(folder):
    layers = _index(folder / "layers.csv", "case", "tick", "method")
    _expect("V51 layer records", len(layers), 76 * 4)
    # Each pair gives excess position-ticks for the box and blind methods.
    targets = {
        "ring2": (7, 81),
        "ring3": (5, 57),
        "ring4": (10, 91),
        "grid": (3236, 13997),
    }
    findings = []
    for case, target in targets.items():
        box_extra = blind_extra = 0
        for tick in range(28 if case == "grid" else 16):
            label = f"V51 {case} tick {tick}"
            exact, box, blind = (
                layers[case, str(tick), m] for m in ("exact", "box", "blind")
            )
            # Counts can refute inclusion but cannot prove membership of individual pairs.
            for row in (box, blind):
                for unit, field in (
                    ("pos", "positions"),
                    ("pair", "pairs"),
                    ("triple", "triples"),
                ):
                    _expect(
                        f"{label} {row['method']} missing {unit}",
                        int(row[f"missing_{unit}"]),
                        0,
                    )
                    excess = int(row[field]) - int(exact[field])
                    _expect(
                        f"{label} {row['method']} extra {unit}",
                        int(row[f"extra_{unit}"]),
                        excess,
                    )
                    if not 0 <= excess <= int(blind[field]) - int(exact[field]):
                        raise ValueError(f"{label}: inconsistent {field} counts")
            box_extra += int(box["extra_pos"])
            blind_extra += int(blind["extra_pos"])
        _expect(f"V51 {case} excess positions", (box_extra, blind_extra), target)
        findings.append(f"{case} {1 - box_extra / blind_extra:.2%}")
    print(
        "V51 no reported box omissions in 76 layers; blind excess removed: "
        + ", ".join(findings)
    )


def _trials(folder):
    keys = ("seed", "rep", "radius", "mode")
    trials = _index(folder / "trials.csv", *keys)
    ticks = _index(folder / "ticks.csv", *keys, "tick")
    _expect("V53 trials", len(trials), 120)
    _expect("V53 replies", len(ticks), 9600)
    modes = ("local", "commit", "rollback", "demand")
    targets = {
        "3": (0.99, 3.65, 3.47, 1.32, 8.35),
        "40": (1.39, 3.95, 3.70, 2.24, 11.88),
        "80": (2.20, 4.28, 3.83, 3.46, 10.28),
    }
    wins = 0
    for radius, target in targets.items():
        times = {mode: [] for mode in modes}
        worst = 0
        for seed in range(48000, 48005):
            for rep in ("0", "1"):
                for mode in modes:
                    key = (str(seed), rep, radius, mode)
                    trial = trials[key]
                    latencies = []
                    for i in range(80):
                        row = ticks[*key, str(i)]
                        due = int(row["due"])
                        receipt = int(row["receipt"])
                        deadline = int(row["deadline"])
                        _expect(
                            f"V53 {key} tick {i} budget (ns)",
                            deadline - due,
                            20_000_000,
                        )
                        if not due <= receipt <= deadline or int(row["late"]):
                            raise ValueError(
                                f"V53 {key} tick {i}: invalid or late receipt"
                            )
                        latencies.append((receipt - due) / 1_000_000)
                    _expect(f"V53 {key} late", int(trial["late"]), 0)
                    _near(
                        f"V53 {key} median", median(latencies), float(trial["median"])
                    )
                    _near(f"V53 {key} maximum", max(latencies), float(trial["max"]))
                    times[mode].append(median(latencies))
                    worst = max(worst, max(latencies))
                wins += sum(times["local"][-1] < times[m][-1] for m in modes[1:])
        observed = tuple(round(median(times[m]), 2) for m in modes)
        _expect(
            f"V53 radius {radius} medians and worst (ms)",
            (*observed, round(worst, 2)),
            target,
        )
    _expect("V53 lower local medians", wins, 90)
    print(
        f"V53 local median lower in {wins}/90 paired comparisons; {len(ticks):,} replies within 20 ms."
    )


def _sampling(folder):
    runs = _index(folder / "runs.csv", "scene", "arm", "seed")
    scenes = ("xyz", "rpy", "360", "desk2", "floor", "room")
    _expect("V52 runs", len(runs), 162)
    losses = {}
    for arm in ("greedy", "cyclic", "oldest12", "uniform8", "uniform4", "random"):
        seeds = range(5200, 5208) if arm in ("uniform8", "uniform4", "random") else (0,)
        losses[arm] = [
            fmean(float(runs[s, arm, str(i)]["loss"]) for i in seeds) for s in scenes
        ]
    targets = {
        "greedy": (0.00372238689, ("xyz", "floor", "room")),
        "cyclic": (0.00305866719, ("rpy", "floor")),
    }
    both = set(scenes)
    findings = []
    for arm, (target, expected_wins) in targets.items():
        delta = [a - b for a, b in zip(losses["uniform8"], losses[arm])]
        wins = tuple(s for s, d in zip(scenes, delta) if d < 0)
        both.intersection_update(wins)
        _expect(f"V52 wins over {arm}", wins, expected_wins)
        _near(f"V52 excess over {arm}", fmean(delta), target)
        findings.append(f"{len(wins)}/6 vs. {arm} ({fmean(delta):+.5f} mean loss)")
    best = min(losses, key=lambda arm: fmean(losses[arm]))
    _expect("V52 lowest mean loss", best, "oldest12")
    _near("V52 oldest reserve loss", fmean(losses[best]), 0.19351294807)
    print(
        "V52 greedy 16 + uniform 8 wins: "
        + ", ".join(findings)
        + "; both on "
        + ", ".join(sorted(both))
    )


def check(paper: str, results: Path) -> None:
    """Check one paper against the supplied volume_results directory."""
    if paper == "inference":
        _inference(results / "v50")
    elif paper == "control":
        _layers(results / "v51")
        _trials(results / "v53")
    elif paper == "sampling":
        _sampling(results / "v52")
    else:
        raise ValueError(f"Unknown paper: {paper!r}")
