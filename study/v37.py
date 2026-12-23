"""V37. Paired pursuit of an exogenous target. Scalar series are tick by seed."""

import csv
import sys
from pathlib import Path

import numpy as np
from scipy.stats import t as student

TRAIN = range(370000, 370016)
TEST = range(371000, 371064)
CASES = {"sham": (6, 3), "slow": (2, 2), "fast": (18, 5)}
HANDOVER = 64
rng = np.random.default_rng(35001)
W = rng.normal(0, 0.16, (16, 16))
U = rng.uniform(-1, 1, 16)


def target(seeds, case):
    streams = [np.random.default_rng(s) for s in seeds]
    goals = np.array([r.uniform(-1, 1, 16) for r in streams]).T
    noise = np.array([r.normal(0, 0.018, 192) for r in streams]).T
    x = v = 0.0
    positions = []
    for tick, goal in enumerate(goals.repeat(12, axis=0)):
        k, d = CASES[case if tick >= HANDOVER else "sham"]
        v = v + 0.1 * np.clip(k * (goal - x) - d * v, -6, 6)
        x = x + 0.1 * v
        positions.append(x)
    return np.array(positions), positions + noise


def recurrent(state, value):
    return np.tanh(state @ W.T + value[..., None] * U)


def readout():
    _, z = target(TRAIN, "sham")
    state = np.zeros((len(TRAIN), 16))
    features = []
    for value in z[:-1]:
        state = recurrent(state, value)
        features.append(state)
    x = np.vstack(features)
    return np.linalg.solve(x.T @ x + 0.1 * np.eye(16), x.T @ z[1:].ravel())


def dot(a, b):
    return np.sum(a * b, axis=-1)


def fit(z, family, prior):
    n = z.shape[1]
    if family == "reservoir":
        h = np.zeros((n, 16))
        w = np.tile(prior, (n, 1))
        for y in z:
            error = y - dot(h, w)
            w += (0.25 * error / (0.1 + dot(h, h)))[:, None] * h
            h = recurrent(h, y)
            yield w, h
        return

    w = np.tile([1.0, 0.0], (n, 1))
    p = np.tile(5 * np.eye(2), (n, 1, 1))
    gram = np.zeros_like(p)
    rhs = np.zeros_like(w)
    count = np.zeros(n, int)
    score = np.zeros(n)
    x = np.zeros_like(w)
    for tick, y in enumerate(z):
        if tick >= 2:
            error = y - dot(w, x)
            if family == "rls":
                v = (p @ x[..., None])[..., 0]
                gain = v / (0.95 + dot(x, v))[:, None]
                w += gain * error[:, None]
                p = (p - gain[:, :, None] * v[:, None, :]) / 0.95
            else:
                score = np.where(
                    count >= 4, np.maximum(0, score + abs(error) - 0.05), 0
                )
                reset = score >= 0.18
                gram[reset] = rhs[reset] = count[reset] = score[reset] = 0
                gram += x[:, :, None] * x[:, None, :]
                rhs += x * y[:, None]
                count += 1
                w = np.linalg.solve(gram + 0.002 * np.eye(2), rhs[..., None])[..., 0]
        x = np.stack((y, x[:, 0]), axis=1)
        yield w, x


def pursue(z, family, prior):
    weights = []
    steps = []
    x = v = a = np.zeros((2, z.shape[1]))
    for tick, (w, state) in enumerate(fit(z, family, prior)):
        weights.append(w.copy())
        if tick < HANDOVER:
            f = np.broadcast_to(z[tick], x.shape)
        else:
            pair = np.stack((w, weights[HANDOVER - 1]))
            features = np.broadcast_to(state, pair.shape)
            for _ in range(4):
                f = np.clip(dot(pair, features), -1.5, 1.5)
                if family == "reservoir":
                    features = recurrent(features, f)
                else:
                    features = np.stack((f, features[..., 0]), axis=-1)
        request = np.clip(12 * (f - x) - 5 * v, -4, 4)
        a = a + 0.35 * (request - a)
        v = v + 0.1 * a
        x = x + 0.1 * v
        steps.append((f, request, a, v, x))
    return np.array(weights), np.array(steps).transpose(1, 2, 0, 3)


def save(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    prior = readout()
    truth, sensor = map(np.array, zip(*(target(TEST, case) for case in CASES)))
    archive = {"seed": list(TEST), "readout": prior, "target": truth, "sensor": sensor}
    episodes, contrasts = [], []
    for family in ("rls", "segment", "reservoir"):
        fitted, traces = zip(*(pursue(z, family, prior) for z in sensor))
        archive[family + "_weights"] = np.array(fitted)
        for name, values in zip(
            ("forecast", "command", "acceleration", "velocity", "position"),
            np.stack(traces, axis=1),
        ):
            archive[family + "_" + name] = values
        error = abs(archive[family + "_position"] - truth[:, None])
        losses = 1000 * error[:, :, HANDOVER:].mean(axis=2)
        gains = losses[:, 1] - losses[:, 0]
        for i, case in enumerate(CASES):
            for seed, continued, frozen in zip(TEST, *losses[i]):
                episodes.append(
                    {
                        "family": family,
                        "case": case,
                        "seed": seed,
                        "continued_mm": continued,
                        "frozen_mm": frozen,
                    }
                )
            for adjusted in [False, True] if i else [False]:
                delta = gains[i] - gains[0] if adjusted else gains[i]
                mean = delta.mean()
                se = delta.std(ddof=1) / np.sqrt(len(TEST))
                half = student.ppf(0.975, len(TEST) - 1) * se
                lower = mean - student.isf(0.05 / 12, len(TEST) - 1) * se if i else ""
                contrasts.append(
                    {
                        "family": family,
                        "case": case,
                        "minus_sham": int(adjusted),
                        "mean_mm": mean,
                        "lo95": mean - half,
                        "hi95": mean + half,
                        "positive": sum(delta > 0),
                        "negative": sum(delta < 0),
                        "lower_mm": lower,
                    }
                )
    np.savez_compressed(out / "steps.npz", **archive)
    save(out / "episodes.csv", episodes)
    save(out / "contrasts.csv", contrasts)
    print((out / "contrasts.csv").read_text())


if __name__ == "__main__":
    run(Path(sys.argv[1]))
