"""V50 independent reconstruction from seeds and prior vectors. No torch or fit code."""

import csv
import math
import sys
from pathlib import Path

import numpy as np

REGIMES = {
    "sham": (6, 3),
    "slow": (2, 2),
    "fast": (18, 5),
    "half_slow": (4, 2.5),
    "half_fast": (12, 4),
}


def streams(k, d):
    rngs = [
        np.random.default_rng(510000 + b * 100 + j)
        for b in range(20)
        for j in range(64)
    ]
    goals = np.stack([r.uniform(-1, 1, 16) for r in rngs])
    noise = np.stack([r.normal(0, 0.018, 192) for r in rngs])
    truth = np.zeros_like(noise)
    v = 0.0
    for t in range(192):
        p = truth[:, t - 1]
        gain, drag = (6, 3) if t < 64 else (k, d)
        v = v + 0.1 * np.clip(gain * (goals[:, t // 12] - p) - drag * v, -6, 6)
        truth[:, t] = p + 0.1 * v
    return truth, truth + noise


def predict(theta, x):
    w = theta[..., :64].reshape(*theta.shape[:-1], 8, 8)
    h = np.tanh(np.einsum("...ij,...j->...i", w, x) + theta[..., 64:72])
    return np.sum(theta[..., 72:80] * h, axis=-1) + theta[..., 80], h


def replay(truth, z, prior, near, cap):
    # Policy order differs from the scorer: nearest, capped, latest, frozen.
    n = len(z)
    ii = np.arange(n)
    windows = np.lib.stride_tricks.sliding_window_view(z, 8, axis=1)
    theta = np.repeat(prior.astype(float), 64, axis=0)[:, None, :]
    x = v = a = np.zeros((n, 1))
    loss = np.zeros((n, 4))
    ties = 0
    for t in range(192):
        if t == 64:
            theta = theta.repeat(4, axis=1)
        if t >= 11:
            q = windows[:, t - 7]
            dist = np.linalg.norm(windows[:, : t - 10] - q[:, None], axis=2)
            labels = [near[:, t - 11]]
            if t >= 64:
                labels.append(cap[:, t - 64])
            for s, oldest in zip(labels, [11, t - 11]):
                assert ((s >= oldest) & (s <= t)).all()
                best = dist[:, oldest - 11 :].argmin(axis=1) + oldest
                assert (dist[ii, s - 11] - dist[ii, best - 11]).max() < 2e-6
                for j in np.flatnonzero(best != s):
                    gap = dist[j, s[j] - 11] - dist[j, best[j] - 11]
                    print(
                        "near tie: seed",
                        510000 + j // 64 * 100 + j % 64,
                        "tick",
                        t,
                        "first eligible",
                        oldest,
                        "selected",
                        s[j],
                        "argmin",
                        best[j],
                        "distance gap",
                        gap,
                    )
                    ties += 1
            if t >= 64:
                labels.append(np.full(n, t))
            idx = np.column_stack(labels)
            inp = windows[ii[:, None], idx - 11]
            trainable = theta[:, : len(labels)]
            pred, h = predict(trainable, inp)
            grad = trainable[..., 72:80] * (1 - h * h)
            dw = np.einsum("...i,...j->...ij", grad, inp).reshape(n, len(labels), 64)
            jac = np.concatenate([dw, grad, h, np.ones((*idx.shape, 1))], axis=2)
            trainable -= 0.002 * (pred - z[ii[:, None], idx])[..., None] * jac
        f = z[:, t, None] if t < 64 else predict(theta, q[:, None])[0].clip(-1.5, 1.5)
        a = 0.65 * a + 0.35 * np.clip(12 * (f - x) - 5 * v, -4, 4)
        v = v + a / 10
        x = x + v / 10
        if t >= 64:
            loss += np.abs(x - truth[:, t, None])
    return loss * 1000 / 128, ties


def read(out, name):
    with (out / (name + ".csv")).open() as stream:
        return list(csv.DictReader(stream))


def audit(out):
    rows = read(out, "episodes")
    checks = read(out, "reference")
    ages = read(out, "ages")
    assert len(rows) == 6400 and len(checks) == 100 and len(ages) == 10
    blocks = {}
    max_error = 0.0
    ties = 0
    with np.load(out / "steps.npz", allow_pickle=False) as archive:
        priors = archive["priors"]
        assert priors.shape == (20, 81) and np.unique(priors, axis=0).shape[0] == 20
        for case, coeff in REGIMES.items():
            labels = []
            for arm, length in [("nearest", 181), ("capped", 128)]:
                selected = archive[case + "_" + arm]
                assert selected.shape == (20, 64, length) and selected.dtype == np.uint8
                labels.append(selected.reshape(1280, length).astype(int))
                s = labels[-1][:, -128:]
                age = np.arange(64, 192) - s
                (entry,) = [r for r in ages if r["case"] == case and r["arm"] == arm]
                assert int(entry["queries"]) == 163840
                assert int(entry["latest"]) == np.count_nonzero(age == 0)
                assert int(entry["pre_switch"]) == np.count_nonzero(s < 64)
                assert (
                    float(entry["median"]) == np.median(age)
                    and int(entry["max"]) == age.max()
                )
            if case == "sham":
                prefix = labels[0][:, :53]
            np.testing.assert_array_equal(prefix, labels[0][:, :53])
            actual, tied = replay(*streams(*coeff), priors, *labels)
            ties += tied
            data = [r for r in rows if r["case"] == case]
            refs = [r for r in checks if r["case"] == case]
            assert len(data) == 1280 and len(refs) == 20
            for i, r in enumerate(data):
                b, j = divmod(i, 64)
                assert int(r["block"]) == b and int(r["seed"]) == 510000 + 100 * b + j
                if j == 0:
                    assert (
                        refs[b]["seed"] == r["seed"] and refs[b]["block"] == r["block"]
                    )
                    assert 0 <= float(refs[b]["max_forecast_error_m"]) < 2e-5
            reported = np.array(
                [
                    [float(r[k]) for k in ("nearest", "capped", "latest", "freeze")]
                    for r in data
                ]
            )
            err = abs(actual - reported).max()
            print(
                case,
                "argmin differences",
                tied,
                "max abs loss error (mm)",
                err,
                flush=True,
            )
            assert err < 0.02
            max_error = max(err, max_error)
            n, c, l, f = reported.reshape(20, 64, 4).mean(axis=1).T
            blocks["G_" + case] = l - n
            blocks["C_" + case] = l - c
            blocks["F_" + case] = f - n
            if case == "sham":
                offset = n - c
            else:
                blocks["D_" + case] = l - n - blocks["G_sham"]
                blocks["H_" + case] = n - c - offset
    for case in ("slow", "fast"):
        blocks["dose_" + case] = blocks["G_" + case] - blocks["G_half_" + case]
    verify_stats(out, blocks)
    print(
        "25,600 trajectories; 1,977,600 choices;",
        ties,
        "argmin discrepancies; max loss error (mm)",
        max_error,
        "max scalar forecast error (m)",
        max(float(r["max_forecast_error_m"]) for r in checks),
    )


def verify_stats(out, blocks):
    saved = read(out, "blocks")
    tests = read(out, "tests")
    assert [int(r["block"]) for r in saved] == list(range(20))
    assert len(tests) == 25 and {r["contrast"] for r in tests} == set(blocks)
    positive = {"G_sham", "F_slow", "F_fast", "H_slow", "H_fast"}
    negative = {
        "D_slow",
        "D_fast",
        "D_half_slow",
        "D_half_fast",
        "dose_slow",
        "dose_fast",
        "G_slow",
        "G_fast",
    }
    for r in tests:
        key = r["contrast"]
        values = np.array([float(b[key]) for b in saved])
        np.testing.assert_allclose(values, blocks[key], atol=1e-10, rtol=0)
        mean = values.mean()
        radius = 2.093024054408263 * math.sqrt(sum((values - mean) ** 2) / 380)
        np.testing.assert_allclose(
            [float(r[k]) for k in ("mean", "lo", "hi", "minimum", "maximum")],
            [mean, mean - radius, mean + radius, min(values), max(values)],
            rtol=0,
            atol=1e-10,
        )
        assert int(r["positive"]) == sum(values > 0) and int(r["negative"]) == sum(
            values < 0
        )
        if key in positive | negative:
            sign = 1 if key in positive else -1
            assert int(r["direction"]) == sign
            wins = sum(values * sign > 0)
            p = sum(math.comb(20, j) for j in range(wins, 21)) / 2**20
            assert float(r["p"]) == p and float(r["adjusted"]) == min(1, 13 * p)
            assert int(r["passed"]) == int(wins >= 17)
        else:
            assert not any(r[k] for k in ("direction", "p", "adjusted", "passed"))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit(Path(sys.argv[1]))
