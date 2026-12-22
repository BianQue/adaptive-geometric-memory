"""Rebuild every historical example choice and SGD trajectory without torch."""

import csv
import sys
from pathlib import Path

import numpy as np

from v44_audit import series


def forecast(theta, x):
    h = np.tanh(theta[:64].reshape(8, 8) @ x + theta[64:72])
    return theta[72:80] @ h + theta[80], h


def step(theta, z, s):
    x = z[s - 11 : s - 3]
    pred, h = forecast(theta, x)
    back = theta[72:80] * (1 - h * h)
    return theta - 0.002 * (pred - z[s]) * np.concatenate(
        [np.outer(back, x).ravel(), back, h, [1.0]]
    )


def audit(out):
    with (out / "episodes.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 576
    data = np.load(out / "steps.npz", allow_pickle=False)
    err = 0.0
    ties = 0
    for m, case in enumerate(("sham", "slow", "fast")):
        trace = data[case + "_trace"]
        labels = data[case + "_label"]
        assert trace.shape == (96, 192, 2, 3) and labels.shape == (96, 181)
        for j in range(96):
            truth, z = series(471000 + j, m)
            examples = np.lib.stride_tricks.sliding_window_view(z, 8)
            state = data["prior"].astype(float)
            x = v = a = np.zeros(3)
            for t in range(192):
                if t == 64:
                    frozen = state.copy()
                    recent = state.copy()
                if t >= 11:
                    s = int(labels[j, t - 11])
                    assert 11 <= s <= t
                    distances = np.linalg.norm(
                        examples[: t - 10] - examples[t - 7], axis=1
                    )
                    assert distances[s - 11] - distances.min() < 2e-6
                    ties += int(np.argmin(distances) != s - 11)
                    state = step(state, z, s)
                    if t >= 64:
                        recent = step(recent, z, t)
                if t < 64:
                    pred = np.full(3, z[t])
                else:
                    pred = np.clip(
                        [
                            forecast(w, examples[t - 7])[0]
                            for w in (state, frozen, recent)
                        ],
                        -1.5,
                        1.5,
                    )
                f = trace[j, t, 0]
                err = max(err, abs(pred - f).max())
                a = 0.65 * a + 0.35 * np.clip(12 * (f - x) - 5 * v, -4, 4)
                v = v + a / 10
                x = x + v / 10
                assert abs(x - trace[j, t, 1]).max() < 1e-10
            loss = 1000 * abs(trace[j, 64:, 1] - truth[64:, None]).mean(axis=0)
            for k, name in enumerate(("freeze", "recent")):
                r = rows[2 * (96 * m + j) + k]
                assert (
                    int(r["seed"]) == 471000 + j
                    and r["case"] == case
                    and r["family"] == name
                )
                assert (
                    abs(float(r["continued_mm"]) - loss[0]) < 1e-9
                    and abs(float(r["frozen_mm"]) - loss[k + 1]) < 1e-9
                )
    print(
        "52128 example choices; 864 trajectories; near ties:",
        ties,
        "maximum forecast difference:",
        err,
    )
    assert err < 2e-5


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit(Path(sys.argv[1]))
