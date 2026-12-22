"""Audit the upstream adaptation path with analytic gradients and NumPy alone."""

import csv
import sys
from pathlib import Path

import numpy as np


def series(seed, case):
    rng = np.random.default_rng(seed)
    goals = rng.uniform(-1, 1, 16)
    noise = rng.normal(0, 0.018, 192)
    pos = vel = 0.0
    truth = []
    for t in range(192):
        k, d = [(6, 3), (2, 2), (18, 5)][case if t >= 64 else 0]
        vel += 0.1 * max(-6, min(6, k * (goals[t // 12] - pos) - d * vel))
        pos += 0.1 * vel
        truth.append(pos)
    return np.array(truth), np.array(truth) + noise


def predict(theta, x):
    hidden = np.tanh(theta[:64].reshape(8, 8) @ x + theta[64:72])
    w = theta[72:80]
    grad = w * (1 - hidden**2)
    return w @ hidden + theta[80], (np.outer(x, grad).ravel(), grad, hidden, np.ones(1))


def check(out, block=None):
    with (out / "episodes.csv").open() as f:
        rows = list(csv.DictReader(f))
    n = 96 if block is None else 32
    base = 441000 if block is None else 461000 + 100 * block
    if block is not None:
        rows = [r for r in rows if int(r["block"]) == block]
    assert len(rows) == n * 3
    data = np.load(
        out / ("steps.npz" if block is None else f"block{block}.npz"),
        allow_pickle=False,
    )
    prior = data["prior"].astype(float)
    largest = 0.0
    changes = 0
    for m, case in enumerate(("sham", "slow", "fast")):
        trace = data[case + "_trace"]
        params = data[case + "_weights"]
        assert trace.shape == (n, 192, 4, 2) and params.shape == (n, 192, 81)
        assert np.array_equal(
            trace[:, :64], data["sham_trace"][:, :64]
        ) and np.array_equal(params[:, :64], data["sham_weights"][:, :64])
        for j in range(n):
            row = rows[n * m + j]
            seed = base + j
            assert row["case"] == case and int(row["seed"]) == seed
            truth, z = series(seed, m)
            a = v = x = np.zeros(2)
            state = prior.copy()
            cov = [np.eye(n) * 0.01 for n in (64, 8, 8, 1)]
            for t in range(192):
                if t == 64:
                    frozen = state.copy()
                if t >= 11:
                    y, blocks = predict(state, z[t - 11 : t - 3])
                    updates = []
                    for k, h in enumerate(blocks):
                        p = cov[k]
                        ph = p @ h
                        gain = ph / (0.995 + h @ ph)
                        updates.append(0.25 * (z[t] - y) * gain)
                        cov[k] = (
                            p - np.outer(gain, h @ p) + 1e-5 * np.eye(len(h))
                        ) / 0.995
                    updates[0] = updates[0].reshape(8, 8).T.ravel()
                    state += np.concatenate(updates)
                largest = max(largest, abs(state - params[j, t]).max())
                if t < 64:
                    forecast = np.full(2, z[t])
                else:
                    forecast = np.clip(
                        [predict(w, z[t - 7 : t + 1])[0] for w in (state, frozen)],
                        -1.5,
                        1.5,
                    )
                    changes += int(not np.array_equal(params[j, t], params[j, 63]))
                actual = trace[j, t, 0]
                assert abs(forecast - actual).max() < 2e-5
                a = 0.65 * a + 0.35 * np.clip(12 * (actual - x) - 5 * v, -4, 4)
                v = v + a / 10
                x = x + v / 10
                assert abs(trace[j, t, 1:] - np.stack([a, v, x])).max() < 1e-10
            err = abs(trace[j, 64:, 3] - truth[64:, None]).sum(axis=0) * 1000 / 128
            assert (
                abs(err - [float(row[c]) for c in ("continued_mm", "frozen_mm")]).max()
                < 1e-9
            )
    assert largest < 2e-5 and changes == n * 384
    print(
        f"{3 * n} traces; {576 * n} ticks; {changes} changed weights. Max parameter discrepancy:",
        largest,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    check(Path(sys.argv[1]))
