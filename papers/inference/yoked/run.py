"""Rotate V50 selection schedules between streams while keeping labels local."""

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "study"
sys.path.insert(0, str(STUDY))
from v50_audit import REGIMES, predict, streams


def experiment(truth, z, prior, selected):
    n = len(z)
    windows = np.lib.stride_tricks.sliding_window_view(z, 8, axis=1)
    theta = np.repeat(prior.astype(float), 64, axis=0)[:, None, :]
    x = v = a = np.zeros((n, 1))
    loss = np.zeros((n, 5))
    for t in range(192):
        if t == 64:
            theta = theta.repeat(5, axis=1)
        if t >= 11:
            own = selected[:, :, t - 11].astype(int)
            if own.min() < 11 or own.max() > t:
                raise ValueError("Immature selection")
            indices = [own.ravel()]
            if t >= 64:
                indices.append(np.full(n, t))
                for step in (1, 17, 32):
                    donor = np.roll(own, -step, axis=1)
                    np.testing.assert_array_equal(np.sort(own), np.sort(donor))
                    indices.append(donor.ravel())
            s = np.column_stack(indices)
            j = np.arange(n)[:, None]
            inp = windows[j, s - 11]
            y, h = predict(theta, inp)
            delta = theta[..., 72:80] * (1 - h * h)
            dw = (delta[..., None] * inp[..., None, :]).reshape(n, len(indices), 64)
            grad = np.concatenate([dw, delta, h, np.ones_like(y[..., None])], axis=-1)
            theta -= 0.002 * (y - z[j, s])[..., None] * grad
        forecast = (
            z[:, t, None]
            if t < 64
            else predict(theta, windows[:, None, t - 7])[0].clip(-1.5, 1.5)
        )
        a = 0.65 * a + 0.35 * (12 * (forecast - x) - 5 * v).clip(-4, 4)
        v = v + 0.1 * a
        x = x + 0.1 * v
        if t >= 64:
            loss += abs(x - truth[:, t, None])
    return loss * (1000 / 128)


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    with (
        np.load(STUDY / "volume_results/v50/steps.npz", allow_pickle=False) as traces,
        (out / "loss.csv").open("w", newline="") as f,
    ):
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "regime",
                "block",
                "seed",
                "own",
                "latest",
                "rotate1",
                "rotate17",
                "rotate32",
            ]
        )
        for name, coeff in REGIMES.items():
            loss = experiment(
                *streams(*coeff), traces["priors"], traces[name + "_nearest"]
            )
            for i, row in enumerate(loss):
                block, offset = divmod(i, 64)
                w.writerow(
                    [
                        name,
                        block,
                        510000 + 100 * block + offset,
                        *[f"{v:.8f}" for v in row],
                    ]
                )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
