"""Paired fixed-budget replay. Only observe() accepts current data in a policy."""

import csv
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import convolve

ROOT = Path(__file__).resolve().parents[3]
IDS = np.arange(192)
KERNEL = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]])
DEGREE = convolve(np.ones((12, 16)), KERNEL, mode="constant").ravel()
ARMS = ("all", "random", "selected", "greedy", "cycle")


def loss(new, old):
    d = np.minimum(np.abs(new.astype(np.int32) - old), 500)
    d[(new == 0) != (old == 0)] = 500
    return d.sum(1) / (500 * d.shape[1])


def world(j, seed):
    noise = np.random.default_rng(seed).random((241, 192))
    offset = 4 * (np.arange(240)[:, None] // 30) if j == 1 else 0
    hot = (IDS - offset) % 16 < 4
    changes = noise < 0.5
    if j != 2:
        changes[1:] = noise[1:] < np.where(hot, 0.32, 0.008)
    return (1000 + 750 * (changes.cumsum(0) % 2)).astype("uint16")[:, :, None]


class Fit:
    def __init__(self):
        self.g = np.zeros((6, 6))
        self.h = np.zeros(6)

    def rank(self, x, age):
        score = x @ np.linalg.solve(self.g + np.eye(6), self.h)
        return np.lexsort((IDS, -age, -score))

    def learn(self, x, y):
        self.g = 0.95 * self.g + x.T @ x
        self.h = 0.95 * self.h + x.T @ y


def mixed(order, u):
    keep = np.ones(192, bool)
    keep[u] = False
    return np.concatenate((u, order[keep[order]][:12]))


class Policy:
    def __init__(self, arm, first):
        self.arm = arm
        self.cache = first.copy()
        self.last = np.zeros(192, int)
        self.rate = np.zeros(192)
        self.fit = Fit()

    def propose(self, t, u):
        age = t - self.last
        nearby = convolve(self.rate.reshape(12, 16), KERNEL, mode="constant")
        x = np.column_stack(
            (
                np.ones(192),
                age / 8,
                self.rate,
                nearby.ravel() / DEGREE,
                (self.cache == 0).mean(1),
                age * self.rate,
            )
        )
        order = self.fit.rank(x, age)
        if self.arm == "cycle":
            ids = np.arange(24) + 24 * ((t - 1) % 8)
        elif self.arm == "greedy":
            ids = order[:24]
        else:
            ids = mixed(order, u)
        assert len(ids) == len(set(ids)) == 24
        return ids, x, order

    def observe(self, t, ids, x, new):
        y = loss(new, self.cache[ids])
        train = {"random": slice(12), "selected": slice(12, 24)}.get(
            self.arm, slice(None)
        )
        self.fit.learn(x[ids[train]], y[train])
        self.rate[ids] = y / (t - self.last[ids])
        self.cache[ids] = new
        self.last[ids] = t
        return y


def episode(frames, regime, seed, action):
    rng = np.random.default_rng(action)
    policies = {name: Policy(name, frames[0]) for name in ARMS}
    logger = policies["all"]
    r, s, clone = Fit(), Fit(), Fit()
    withheld = frames[0].copy()
    trace = hashlib.sha256()
    steps = []
    for t in range(1, len(frames)):
        u = rng.permutation(192)[:12]
        choices = {name: p.propose(t, u) for name, p in policies.items()}
        ids, x, order = choices["all"]
        age = t - logger.last
        rr, ss = r.rank(x, age), s.rank(x, age)
        a, b = mixed(rr, u), mixed(ss, u)
        assert np.array_equal(mixed(clone.rank(x, age), u), ids)
        assert t > 1 or np.array_equal(a, b)
        current = frames[t]
        observed = current[ids]
        y = logger.observe(t, ids, x, observed)
        r.learn(x[u], y[:12])
        s.learn(x[ids[12:]], y[12:])
        clone.learn(x[ids], y)
        withheld[ids[12:]] = observed[12:]
        for name in ARMS[1:]:
            chosen, features, _ = choices[name]
            policies[name].observe(t, chosen, features, current[chosen])

        # Reconstruct pre-write losses after all policy updates. No return to any learner.
        pre = loss(current, logger.cache)
        pre[ids] = y
        total = pre.sum()
        diff = np.zeros(192)
        diff[ss[:24]] += 1
        diff[rr[:24]] -= 1
        stats = {
            "match_r": (total - pre[a].sum()) / 192,
            "match_s": (total - pre[b].sum()) / 192,
            "changed": 24 - len(set(a) & set(b)),
            "top_gap": diff @ pre / 192,
            "estimate": diff[u] @ y[:12] / 12,
            "pure": (total - pre[order[:24]].sum()) / 192,
            "withheld": loss(current, withheld).mean(),
            "bias_r": y[:12].mean() - pre.mean(),
            "bias_s": y[12:].mean() - pre.mean(),
        }
        for name, p in policies.items():
            chosen = choices[name][0]
            trace.update(chosen.astype("uint8"))
            stats[name] = (
                (total - y.sum()) / 192
                if name == "all"
                else loss(current, p.cache).mean()
            )
            stats[name + "_old"] = np.mean(t - p.last >= 32)
        for proposal in (a, b, rr[:24], ss[:24], order[:24]):
            trace.update(proposal.astype("uint8"))
        steps.append(list(stats.values()))
    return dict(
        regime=regime,
        seed=seed,
        action=action,
        steps=len(steps),
        trace=trace.hexdigest(),
        **dict(zip(stats, np.mean(steps, axis=0))),
    )


def batch(job):
    if isinstance(job, dict):
        name = job["scene"]
        frames = np.load(ROOT / "data/v52" / (name + ".npy"), mmap_mode="r")
        assert frames.shape == (401, 192, 1600) and frames.dtype == np.uint16
        assert hashlib.sha256(frames).hexdigest() == job["tiles_sha256"]
        return [episode(frames, name, 0, seed) for seed in range(6310, 6314)]
    j, k = job
    seed = 73000 + 100 * j + k
    return [
        episode(world(j, seed), ("persistent", "moving", "null")[j], seed, seed + 10000)
    ]


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    records = json.loads((ROOT / "study/volume_results/v52/archives.json").read_text())
    assert {r["scene"] for r in records} == {
        "xyz",
        "rpy",
        "360",
        "desk2",
        "room",
        "floor",
    }
    jobs = records + [(j, k) for j in range(3) for k in range(40)]
    with ProcessPoolExecutor(3) as pool:
        rows = [row for group in pool.map(batch, jobs) for row in group]
    assert len({(r["regime"], r["action"]) for r in rows}) == len(rows) == 144
    with (out / "units.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "paired runs")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]))
