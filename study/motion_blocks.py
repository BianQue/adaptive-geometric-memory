import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import convolve

from depth_stream import TUM, WASHINGTON, read_movie
from planner_run import save

MODES = (
    "cyclic",
    "age",
    "change",
    "learn",
    "cumulative",
    "local",
    "rand281",
    "rand282",
    "rand283",
    "rand284",
)
KERNEL = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]])


def losses(a, b):
    valid = (a != 0) & (b != 0)
    flip = (a == 0) ^ (b == 0)
    d = np.minimum(500, np.abs(a.astype(np.int32) - b))
    return ((d * valid).sum(1) + 500 * flip.sum(1)), flip.sum(), valid.sum()


class Policy:
    def __init__(self, mode, initial):
        self.mode = mode
        self.cache = initial.copy()
        self.last = np.zeros(192, int)
        self.rate = np.zeros(192)
        self.G = np.zeros((6, 6))
        self.h = np.zeros(6)
        self.rng = np.random.default_rng(
            int(mode[4:]) if mode.startswith("rand") else 28
        )

    def choose(self, t, reserve=0):
        age = t - self.last
        adj = (
            convolve(self.rate.reshape(12, 16), KERNEL, mode="constant").ravel()
            / convolve(np.ones((12, 16)), KERNEL, mode="constant").ravel()
        )
        if self.mode == "local":
            adj.fill(0)
        x = np.column_stack(
            (
                np.ones(192),
                age / 8,
                self.rate,
                adj,
                (self.cache == 0).mean(1),
                age * self.rate,
            )
        )
        if self.mode == "cyclic":
            ids = np.arange(24) + 24 * ((t - 1) % 8)
        elif self.mode.startswith("rand"):
            ids = self.rng.choice(192, 24, replace=False)
        else:
            if self.mode == "age":
                score = age
            elif self.mode == "change":
                score = age * (self.rate + 0.005)
            else:
                score = x @ np.linalg.solve(self.G + np.eye(6), self.h)
            ids = np.lexsort((np.arange(192), -age, -score))[:24]
        if reserve:
            oldest = np.lexsort((np.arange(192), -age))[:reserve]
            ids = np.concatenate([oldest, ids[~np.isin(ids, oldest)][: 24 - reserve]])
        return ids, x[ids]

    def update(self, t, ids, x, new):
        y = losses(new, self.cache[ids])[0] / 800000
        discount = 1 if self.mode == "cumulative" else 0.95
        self.G = discount * self.G + x.T @ x
        self.h = discount * self.h + x.T @ y
        self.rate[ids] = y / (t - self.last[ids])
        self.last[ids] = t
        self.cache[ids] = new


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    totals = []
    manifest = []
    rows = []
    for j, name in enumerate((*TUM, *WASHINGTON)):
        frames, keys, meta = read_movie(name)
        manifest.extend(meta)
        a = (
            frames.reshape(len(keys), 12, 40, 16, 40)
            .transpose(0, 1, 3, 2, 4)
            .reshape(len(keys), 192, 1600)
        )
        for mode in MODES:
            policy = Policy(mode, a[0])
            shadow = Policy(mode, a[0])
            audit = np.random.default_rng(28000 + j)
            start = len(rows)
            for t in range(1, len(keys)):
                ids, x = policy.choose(t)
                check, xx = shadow.choose(t)
                assert (
                    len(set(ids)) == 24
                    and np.array_equal(ids, check)
                    and np.array_equal(x, xx)
                )
                visible = np.zeros_like(a[t])
                visible[ids] = a[t, ids]
                shadow.update(t, check, xx, visible[check])
                policy.update(t, ids, x, a[t, ids].copy())
                assert np.array_equal(policy.cache, shadow.cache)
                sample = audit.choice(192, 24, replace=False)
                cost, flips, valid = losses(a[t], policy.cache)
                assert not cost[ids].any()
                rows.append(
                    {
                        "scene": name,
                        "mode": mode,
                        "t": t,
                        "selected": " ".join(map(str, ids)),
                        "audit": " ".join(map(str, sample)),
                        "cost": int(cost.sum()),
                        "probe": int(cost[sample].sum()),
                        "flips": int(flips),
                        "valid": int(valid),
                    }
                )
            g = rows[start:]
            n = len(g)
            count = sum(r["cost"] for r in g)
            changed = sum(r["flips"] for r in g)
            valid = sum(r["valid"] for r in g)
            totals.append(
                {
                    "scene": name,
                    "mode": mode,
                    "frames": n + 1,
                    "blocks": 192 + n * 24,
                    "loss": count / (n * 192 * 800000),
                    "probe": sum(r["probe"] for r in g) / (n * 24 * 800000),
                    "flips": changed / (n * 307200),
                    "valid_mm": (count - 500 * changed) / valid,
                }
            )
        print(name, [round(x["loss"], 5) for x in totals[-10:]], flush=True)
    assert len({r["sha256"] for r in manifest}) == len(manifest)
    save(out / "inputs.csv", manifest)
    save(out / "ticks.csv", rows)
    save(out / "summary.csv", totals)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
