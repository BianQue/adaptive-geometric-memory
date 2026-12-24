"""Reject altered evidence and cross-check the simulator and the statistical decisions."""

import csv
import math
import sys
from pathlib import Path
from statistics import fmean, stdev

import numpy as np
import run
from scipy.stats import binomtest


def check(condition, context):
    if not condition:
        raise ValueError(context)


def flight(seed, fit, change, policy):
    rng = np.random.Generator(np.random.PCG64(seed))
    height = rng.uniform(-0.25, 0.25)
    speed = rng.uniform(-0.3, 0.3)
    bias = rng.uniform(-0.06, 0.06)
    a, b = fit
    observations = []
    total = 0.0
    old = clipped = 0
    for t, gust in enumerate(rng.normal(0.0, 0.45, 128).tolist()):
        x = min(1.0, max(-1.0, speed))
        rule = policy if t >= 48 else "N"
        if t and rule != "F":
            start = {"L": t - 1, "C": t - 12}.get(rule, 0)
            i = min(range(start, t), key=lambda s: abs(observations[s][0] - x))
            q, y = observations[i]
            if t >= 48 and i < 48:
                old += 1
                if rule == "O" and t >= 49:
                    y += change
            correction = 0.22 * (y - (a + b * q))
            a += correction
            b += correction * q
        target = (9.81 - 8 * height - 4 * speed) / min(1.5, max(0.5, a + b * x))
        thrust = min(17.0, max(4.0, target))
        gain = 1 + bias - 0.06 * x + (change if t >= 48 else 0.0)
        before = speed
        speed += 0.05 * (thrust * gain - 9.81 + gust)
        height += 0.05 * speed
        observations.append((x, ((speed - before) / 0.05 + 9.81) / thrust))
        if t >= 48:
            total += abs(height)
            clipped += target != thrust
    return 12.5 * total, old, clipped


def paired(rows):
    result = {}
    for case in ("sham", "down15", "down30", "up15", "up30"):
        subset = [r for r in rows if r["case"] == case]
        check(len(subset) == 32, case)

        def difference(left, right, subset=subset):
            return fmean(
                float(r["mm_" + left]) - float(r["mm_" + right]) for r in subset
            )

        result["G_" + case] = difference("L", "N")
        result["B_" + case] = difference("F", "N")
        if case == "sham":
            baseline = difference("N", "C")
        else:
            result["D_" + case] = difference("L", "N") - result["G_sham"]
            result["H_" + case] = difference("N", "C") - baseline
            result["R_" + case] = difference("N", "O")
    for side in ("down", "up"):
        result["dose_" + side] = result["G_" + side + "30"] - result["G_" + side + "15"]
    return result


def verify_statistics(blocks, tests):
    check({r["contrast"] for r in tests} == set(blocks[0]), "test coverage")
    gate = []
    for row in tests:
        key = row["contrast"]
        values = [b[key] for b in blocks]
        mean = fmean(values)
        margin = 2.06865761041904 * stdev(values) / math.sqrt(24)
        for field, value in {
            "mean": mean,
            "lo": mean - margin,
            "hi": mean + margin,
            "minimum": min(values),
            "maximum": max(values),
        }.items():
            check(abs(float(row[field]) - value) < 1e-7, (key, field))
        pos = sum(v > 0 for v in values)
        neg = sum(v < 0 for v in values)
        check((int(row["positive"]), int(row["negative"])) == (pos, neg), key)
        full = key.endswith("30")
        primary = key.startswith("dose_") or (key.startswith("D_") and full)
        check(int(row["primary"]) == primary, key)
        if key == "G_sham" or (full and key[0] in "HR"):
            alt, n = "+", pos
        elif primary or key.startswith("D_") or (full and key[0] == "G"):
            alt, n = "-", neg
        elif full and key[0] == "B":
            alt, n = "both", max(pos, neg)
        else:
            check(
                not any(row[f] for f in ("alternative", "p", "adjusted", "passed")), key
            )
            continue
        p = binomtest(n, 24, alternative="greater").pvalue
        if alt == "both":
            p = min(1.0, 2 * p)
        adjusted = min(1.0, 15 * p)
        check(row["alternative"] == alt and float(row["p"]) == p, key)
        check(
            float(row["adjusted"]) == adjusted
            and int(row["passed"]) == (adjusted <= 0.05),
            key,
        )
        if primary:
            gate.append(adjusted <= 0.05)
    check(len(gate) == 4, "primary family")
    return all(gate)


def audit(path):
    expected = run.artifacts()
    check({p.name for p in path.iterdir()} == set(expected), "unexpected artifact set")
    for name, data in expected.items():
        check((path / name).read_bytes() == data, "replay mismatch: " + name)

    def read(name):
        return list(
            csv.DictReader((path / (name + ".csv")).read_text("ascii").splitlines())
        )

    fits, trials, stored = read("fits"), read("trials"), read("blocks")
    check((len(fits), len(trials), len(stored)) == (24, 3840, 24), "units")
    changes = {
        "sham": 0.0,
        "down15": -0.15,
        "down30": -0.30,
        "up15": 0.15,
        "up30": 0.30,
    }
    blocks = []
    worst = 0.0
    for b in range(24):
        fit = fits[b]
        check(int(fit["seed"]) == 7610000 + b and int(fit["block"]) == b, b)
        prior = float(fit["intercept"]), float(fit["slope"])
        rng = np.random.default_rng(7610000 + b)
        x = rng.uniform(-1.0, 1.0, 96)
        y = 1 - 0.06 * x + rng.normal(0.0, 0.08, 96)
        check(max(abs(np.polynomial.polynomial.polyfit(x, y, 1) - prior)) < 1e-12, b)
        rows = [r for r in trials if int(r["block"]) == b]
        check(
            {(int(r["trial"]), r["case"]) for r in rows}
            == {(j, case) for j in range(32) for case in changes},
            b,
        )
        for r in rows:
            seed = 7620000 + 100 * b + int(r["trial"])
            check(int(r["seed"]) == seed, seed)
            if r["case"] == "sham":
                check(r["mm_N"] == r["mm_O"], seed)
            check(r["old_L"] == "1" and int(r["old_C"]) <= 12, seed)
            for arm in "NLFCO":
                check(int(r["steps_" + arm]) == (0 if arm == "F" else 80), seed)
                if int(r["trial"]) == 0:
                    loss, old, sat = flight(seed, prior, changes[r["case"]], arm)
                    err = abs(loss - float(r["mm_" + arm]))
                    worst = max(worst, err)
                    check(
                        err < 1e-7
                        and old == int(r["old_" + arm])
                        and sat == int(r["sat_" + arm]),
                        (seed, arm, r["case"], err, old, sat),
                    )
        block = paired(rows)
        check(int(stored[b]["block"]) == b, b)
        for key, value in block.items():
            check(abs(value - float(stored[b][key])) < 1e-7, (b, key))
        blocks.append(block)
    passed = verify_statistics(blocks, read("tests"))
    print(
        f"PASS: exact replay, 600 scalar paths (max error {worst:.3g} mm), 24 blocks, 15 tests."
    )
    print("Primary scientific gate:", "PASS" if passed else "FAIL")


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
