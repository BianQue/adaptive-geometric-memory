"""Regenerate the paired hover study in a new directory."""

import csv
import io
import math
import sys
from pathlib import Path

import numpy as np
from scipy.stats import t as student

BLOCKS, TRIALS, SWITCH, END = 24, 32, 48, 128
DOSES = {"sham": 0.0, "down15": -0.15, "down30": -0.30, "up15": 0.15, "up30": 0.30}
ARMS = "NLFCO"
PRIMARY = ("D_down30", "dose_down", "D_up30", "dose_up")
TESTS = {"G_sham": "+"}
for side in ("down", "up"):
    TESTS.update(
        {
            f"D_{side}15": "-",
            f"D_{side}30": "-",
            f"dose_{side}": "-",
            f"G_{side}30": "-",
            f"B_{side}30": "both",
            f"H_{side}30": "+",
            f"R_{side}30": "+",
        }
    )


def train(seed):
    rng = np.random.default_rng(seed)
    x = rng.uniform(-1, 1, 96)
    y = 1 - 0.06 * x + rng.normal(0, 0.08, 96)
    slope = ((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum()
    return y.mean() - slope * x.mean(), slope


def draw(seed):
    rng = np.random.default_rng(seed)
    return (
        rng.uniform(-0.25, 0.25),
        rng.uniform(-0.3, 0.3),
        rng.uniform(-0.06, 0.06),
        rng.normal(0, 0.45, END),
    )


def simulate(prior, seeds):
    """One row per trial before branching, then trial x world x arm."""
    z, v, offset, shocks = map(np.array, zip(*(draw(s) for s in seeds)))
    a, b = (np.full(TRIALS, p) for p in prior)
    xs, ys = np.zeros((2, TRIALS, END))
    row = np.arange(TRIALS)
    arm = np.full(TRIALS, "N")
    d = np.zeros(TRIALS)
    for tick in range(END):
        if tick == SWITCH:
            copies = len(DOSES) * len(ARMS)
            z, v, a, b, xs, ys, offset, shocks = (
                q.repeat(copies, axis=0) for q in (z, v, a, b, xs, ys, offset, shocks)
            )
            row = np.arange(len(z))
            arm = np.tile(list(ARMS), len(DOSES) * TRIALS)
            d = np.tile(np.repeat(list(DOSES.values()), len(ARMS)), TRIALS)
            error = np.zeros_like(z)
            old, updates, saturated = np.zeros((3, len(z)), dtype=int)
        x = v.clip(-1, 1)
        if tick:
            idx = abs(xs[:, :tick] - x[:, None]).argmin(axis=1)
            if tick >= SWITCH:
                idx[arm == "L"] = tick - 1
                cap = arm == "C"
                idx[cap] = (
                    tick
                    - 12
                    + abs(xs[cap, tick - 12 : tick] - x[cap, None]).argmin(axis=1)
                )
                updates += arm != "F"
                old += (idx < SWITCH) & (arm != "F")
            feature = xs[row, idx]
            label = ys[row, idx]
            if tick > SWITCH:
                label += d * ((arm == "O") & (idx < SWITCH))
            step = np.where(arm == "F", 0.0, 0.22 * (label - (a + b * feature)))
            a += step
            b += step * feature
        demand = (9.81 - 8 * z - 4 * v) / (a + b * x).clip(0.5, 1.5)
        u = demand.clip(4, 17)
        acc = u * (1 + offset - 0.06 * x + d) - 9.81 + shocks[:, tick]
        new_v = v + 0.05 * acc
        xs[:, tick] = x
        ys[:, tick] = ((new_v - v) / 0.05 + 9.81) / u
        v = new_v
        z += 0.05 * v
        if tick >= SWITCH:
            error += abs(z)
            saturated += demand != u
    if not np.isfinite(error).all():
        raise ValueError("nonfinite trajectory")
    shape = (TRIALS, len(DOSES), len(ARMS))
    return {
        key: arr.reshape(shape)
        for key, arr in {
            "mm": 1000 * error / (END - SWITCH),
            "old": old,
            "steps": updates,
            "sat": saturated,
        }.items()
    }


def contrasts(loss):
    effects = {}
    for case, (n, l, f, c, o) in zip(DOSES, loss.mean(axis=0)):
        effects[f"G_{case}"] = l - n
        effects[f"B_{case}"] = f - n
        if case == "sham":
            cap0 = n - c
        else:
            effects[f"D_{case}"] = l - n - effects["G_sham"]
            effects[f"H_{case}"] = n - c - cap0
            effects[f"R_{case}"] = n - o
    for side in ("down", "up"):
        effects[f"dose_{side}"] = effects[f"D_{side}30"] - effects[f"D_{side}15"]
    return effects


def summarize(blocks):
    critical = student.ppf(0.975, BLOCKS - 1)
    for key in blocks[0]:
        if key == "block":
            continue
        values = np.array([b[key] for b in blocks])
        mean = values.mean()
        half = critical * values.std(ddof=1) / math.sqrt(BLOCKS)
        pos, neg = int(sum(values > 0)), int(sum(values < 0))
        direction = TESTS.get(key, "")
        p = adj = passed = ""
        if direction:
            wins = {"+": pos, "-": neg, "both": max(pos, neg)}[direction]
            tail = (
                sum(math.comb(BLOCKS, k) for k in range(wins, BLOCKS + 1)) / 2**BLOCKS
            )
            p = min(1.0, tail * (2 if direction == "both" else 1))
            adj = min(1.0, len(TESTS) * p)
            passed = int(adj <= 0.05)
        yield {
            "contrast": key,
            "mean": mean,
            "lo": mean - half,
            "hi": mean + half,
            "minimum": values.min(),
            "maximum": values.max(),
            "positive": pos,
            "negative": neg,
            "primary": int(key in PRIMARY),
            "alternative": direction,
            "p": p,
            "adjusted": adj,
            "passed": passed,
        }


def encode(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("ascii")


def artifacts():
    fits, trials, blocks = [], [], []
    for b in range(BLOCKS):
        seed = 7610000 + b
        prior = train(seed)
        fits.append(
            {"block": b, "seed": seed, "intercept": prior[0], "slope": prior[1]}
        )
        seeds = [7620000 + 100 * b + j for j in range(TRIALS)]
        metrics = simulate(prior, seeds)
        for j, test_seed in enumerate(seeds):
            for r, case in enumerate(DOSES):
                row = {"block": b, "trial": j, "seed": test_seed, "case": case}
                for metric, data in metrics.items():
                    for k, arm in enumerate(ARMS):
                        row[f"{metric}_{arm}"] = data[j, r, k]
                trials.append(row)
        blocks.append(dict(block=b, **contrasts(metrics["mm"])))
    tests = list(summarize(blocks))
    return {
        name + ".csv": encode(data)
        for name, data in {
            "fits": fits,
            "trials": trials,
            "blocks": blocks,
            "tests": tests,
        }.items()
    }


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=False)
    for filename, content in artifacts().items():
        (dest / filename).write_bytes(content)
