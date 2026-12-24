"""Recompute paired statistics and replay all donor choices with a second implementation."""

import csv
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "study/volume_results/v50"


def check_donors(case, labels, prior):
    from v37 import CASES, target

    CASES.update(half_slow=(4, 2.5), half_fast=(12, 4))
    seeds = [510000 + 100 * b + j for b in range(20) for j in range(64)]
    truth, z = target(seeds, case)
    origins = np.arange(len(seeds))
    shift = np.array([1, 17, 32])[:, None]
    donors = origins // 64 * 64 + (origins % 64 + shift) % 64
    assert (donors != origins).all()
    assert np.array_equal(np.sort(donors), np.tile(origins, (3, 1)))
    params = prior[origins // 64].astype(float)
    w, b, u, c = [
        np.repeat(p[None, ...], 3, axis=0)
        for p in (
            params[:, :64].reshape(-1, 8, 8),
            params[:, 64:72],
            params[:, 72:80],
            params[:, 80],
        )
    ]
    x = np.zeros_like(c)
    v = x.copy()
    a = x.copy()
    loss = x.copy()
    windows = np.lib.stride_tricks.sliding_window_view(z.T, 8, axis=1)
    for t in range(192):
        if t >= 11:
            s = labels.reshape(-1, 181)[origins if t < 64 else donors, t - 11].astype(
                int
            )
            assert np.all((s >= 11) & (s <= t))
            inputs = windows[origins, s - 11]
            h = np.tanh((w @ inputs[..., None])[..., 0] + b)
            error = 0.002 * ((u * h).sum(axis=-1) + c - z[s, origins])
            delta = error[..., None] * u * (1 - h**2)
            w -= delta[..., None] * inputs[..., None, :]
            b -= delta
            u -= error[..., None] * h
            c -= error
        ref = z[t]
        if t >= 64:
            h = np.tanh((w @ z[t - 7 : t + 1].T[..., None])[..., 0] + b)
            ref = ((u * h).sum(axis=-1) + c).clip(-1.5, 1.5)
        a += 0.35 * ((12 * (ref - x) - 5 * v).clip(-4, 4) - a)
        v += a / 10
        x += v / 10
        if t >= 64:
            loss += np.abs(truth[t] - x)
    return (loss.T * 1000 / 128).reshape(20, 64, 3)


def main(out):
    sys.path.insert(0, str(ROOT / "study"))
    with (ARCHIVE / "episodes.csv").open() as f:
        old = {
            (r["case"], int(r["block"]), int(r["seed"])): [
                float(r[k]) for k in ["nearest", "latest"]
            ]
            for r in csv.DictReader(f)
        }
    assert len(old) == 6400
    with (out / "loss.csv").open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == [
            "regime",
            "block",
            "seed",
            "own",
            "latest",
            "rotate1",
            "rotate17",
            "rotate32",
        ]
        m = {}
        ts = {}
        gap = 0
        with np.load(ARCHIVE / "steps.npz", allow_pickle=False) as trace:
            for case in ["sham", "slow", "fast", "half_slow", "half_fast"]:
                data = np.empty((20, 64, 5))
                for b, j in np.ndindex(20, 64):
                    r = next(reader)
                    key = (r["regime"], int(r["block"]), int(r["seed"]))
                    assert key == (case, b, 510000 + 100 * b + j) and None not in r
                    data[b, j] = [float(r[k]) for k in reader.fieldnames[3:]]
                    gap = max(gap, max(abs(data[b, j, :2] - old.pop(key))))
                assert np.isfinite(data).all() and (data >= 0).all()
                np.testing.assert_allclose(
                    data[:, :, 2:],
                    check_donors(case, trace[case + "_nearest"], trace["priors"]),
                    atol=1e-6,
                    rtol=0,
                )
                own, latest, *rot = data.mean(axis=1).T
                donor = np.mean(rot, axis=0)
                m[case] = donor - own
                ts[case] = latest - donor
                wins = int((m[case] > 0).sum())
                adj = (
                    min(1, 3 * sum(math.comb(20, j) for j in range(wins, 21)) / 2**20)
                    if case in ("sham", "slow", "fast")
                    else None
                )
                print(
                    case,
                    "M mean,min,max,positive,adjusted P",
                    *(
                        round(x, 5)
                        for x in (m[case].mean(), m[case].min(), m[case].max())
                    ),
                    wins,
                    adj,
                    "T",
                    round(ts[case].mean(), 5),
                )
        assert next(reader, None) is None and not old and gap <= 0.02
        for r in ["slow", "fast"]:
            for contrast in ["sham", "half_" + r]:
                print(
                    r,
                    "vs",
                    contrast,
                    "delta T, delta M",
                    *(round((x[r] - x[contrast]).mean(), 5) for x in (ts, m)),
                )
        print("Largest discrepancy to original two arms, mm", gap)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
