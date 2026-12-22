"""Rebuild V37 from archived steps without importing the experiment."""

import csv
import sys
from pathlib import Path
from statistics import mean, stdev

import numpy as np
from scipy.special import stdtrit


def check(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=2e-8, rtol=1e-9, equal_nan=False)


def motion(seed, gains):
    r = np.random.default_rng(seed)
    goals = r.uniform(-1, 1, 16)
    x = v = 0.0
    path = []
    for i in range(192):
        k, d = (6, 3) if i < 64 else gains
        v += max(-0.6, min(0.6, (k * (goals[i // 12] - x) - d * v) / 10))
        x += v / 10
        path.append(x)
    return path, np.array(path) + r.standard_normal(192) * 0.018


random = np.random.default_rng(35001)
A = random.standard_normal((16, 16)).T * 0.16
B = random.uniform(-1, 1, 16)


def history(z):
    h = np.zeros((*z.shape, 16))
    for i, y in enumerate(z):
        h[i] = np.tanh(h[i - 1] @ A + np.outer(y, B))
    return h


def training():
    obs = np.array([motion(s, (6, 3))[1] for s in range(370000, 370016)]).T
    design = np.vstack([*history(obs)[:-1], np.eye(16) * np.sqrt(0.1)])
    return np.linalg.lstsq(design, np.r_[obs[1:].ravel(), np.zeros(16)], rcond=None)[0]


def rebuild(z, kind, prior):
    # RLS via discounted normal equations rather than covariance updates.
    if kind == "reservoir":
        h = history(z)
        weights = np.zeros_like(h)
        weights[0] = prior
        for i in range(1, 192):
            x, w = h[i - 1], weights[i - 1]
            residual = z[i] - np.einsum("ij,ij->i", x, w)
            weights[i] = w + x * (residual / (0.4 + 4 * (x * x).sum(1)))[:, None]
        return weights, h
    h = np.stack((z, np.roll(z, 1, axis=0)), axis=2)
    h[0, :, 1] = 0
    weights = np.zeros_like(h)
    weights[:2, :, 0] = 1
    rls = kind == "rls"
    ridge = 0.2 if rls else 0.002
    xx = np.full(64, ridge)
    yy = xx.copy()
    xy = np.zeros(64)
    bx, by = xx * int(rls), xy.copy()
    start = np.full(64, 2)
    score = np.zeros(64)
    for i in range(2, 192):
        x, y = h[i - 1].T
        if rls:
            for term in (xx, yy, xy, bx, by):
                term *= 0.95
        else:
            a, b = weights[i - 1].T
            score = np.maximum(score + abs(z[i] - a * x - b * y) - 0.05, 0)
            score[i - start < 4] = 0
            restart = score >= 0.18
            start[restart] = i
            xx[restart] = yy[restart] = ridge
            xy[restart] = bx[restart] = by[restart] = score[restart] = 0
        xx += x * x
        yy += y * y
        xy += x * y
        bx += x * z[i]
        by += y * z[i]
        weights[i] = (
            np.column_stack((yy * bx - xy * by, xx * by - xy * bx))
            / (xx * yy - xy**2)[:, None]
        )
    return weights, h


def replay(raw, kind, prior):
    arrays = {
        k: raw[kind + "_" + k]
        for k in (
            "weights",
            "forecast",
            "command",
            "acceleration",
            "velocity",
            "position",
        )
    }
    for j, z in enumerate(raw["sensor"]):
        weights, h = rebuild(z, kind, prior)
        check(arrays["weights"][j], weights)
        for arm in (0, 1):
            forecasts = z.copy()
            features = h[64:]
            w = weights[63] if arm else weights[64:]
            for _ in range(4):
                pred = np.clip((features * w).sum(-1), -1.5, 1.5)
                if kind == "reservoir":
                    features = np.tanh(features @ A + pred[..., None] * B)
                else:
                    features = np.stack((pred, features[..., 0]), axis=-1)
            forecasts[64:] = pred
            check(arrays["forecast"][j, arm], forecasts)
    x, v, a = (arrays[k] for k in ("position", "velocity", "acceleration"))

    def lag(series):
        return np.pad(series[:, :, :-1], ((0, 0), (0, 0), (1, 0), (0, 0)))

    u = np.clip(12 * (arrays["forecast"] - lag(x)) - 5 * lag(v), -4, 4)
    check(arrays["command"], u)
    check(a, 0.65 * lag(a) + 0.35 * u)
    check(v, np.cumsum(a, axis=2) / 10)
    check(x, np.cumsum(v, axis=2) / 10)
    assert np.all(np.any(x[:, 0, 64:] != x[:, 1, 64:], axis=1))
    return np.sum(abs(x[:, :, 64:] - raw["target"][:, None, 64:]), axis=2) * 1000 / 128


def audit(out):
    raw = np.load(out / "steps.npz")
    seeds = range(371000, 371064)
    np.testing.assert_array_equal(raw["seed"], list(seeds))
    prior = training()
    check(raw["readout"], prior)
    cases = {"sham": (6, 3), "slow": (2, 2), "fast": (18, 5)}
    for j, gains in enumerate(cases.values()):
        x, z = zip(*(motion(s, gains) for s in seeds))
        check(raw["target"][j], np.array(x).T)
        check(raw["sensor"][j], np.array(z).T)
    episodes = list(csv.DictReader((out / "episodes.csv").read_text().splitlines()))
    contrasts = list(csv.DictReader((out / "contrasts.csv").read_text().splitlines()))
    assert len(episodes) == 576 and len(contrasts) == 15
    for kind in ("rls", "segment", "reservoir"):
        losses = replay(raw, kind, prior)
        gains = losses[:, 1] - losses[:, 0]
        print(kind, "continued, frozen (mm)", losses.mean(-1).round(3))
        for i, case in enumerate(cases):
            for idx, seed in enumerate(seeds):
                e = episodes.pop(0)
                assert (e["family"], e["case"], int(e["seed"])) == (kind, case, seed)
                check(
                    [float(e["continued_mm"]), float(e["frozen_mm"])], losses[i, :, idx]
                )
            for adjust in range(1 + int(i != 0)):
                c = contrasts.pop(0)
                assert (c["family"], c["case"], int(c["minus_sham"])) == (
                    kind,
                    case,
                    adjust,
                )
                d = gains[i] - adjust * gains[0]
                m, se = mean(d), stdev(d) / 8
                check(
                    [float(c[k]) for k in ("mean_mm", "lo95", "hi95")],
                    m + se * stdtrit(63, np.array([0.5, 0.025, 0.975])),
                )
                assert (int(c["positive"]), int(c["negative"])) == (
                    np.count_nonzero(d > 0),
                    np.count_nonzero(d < 0),
                )
                if i:
                    check(float(c["lower_mm"]), m + se * stdtrit(63, 1 / 240))
                else:
                    assert not c["lower_mm"]
    print("Verified 1,152 trajectories, 576 pairs and 15 contrasts.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit(Path(sys.argv[1]))
