"""Independent replay using last-read indices and a sentinel depth for missing values."""

import csv
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MOVIES = ("xyz", "rpy", "360", "desk2", "floor", "room")
GEN = ("persistent", "moving", "null")
ARMS = ("all", "random", "selected", "greedy", "cycle")
I = np.arange(192)


def inclusion(rank):
    """Chance a tile at this one-based rank enters the ranked half."""
    return sum(
        comb(rank - 1, h) * comb(192 - rank, 12 - h)
        for h in range(max(0, rank - 12), 13)
    ) / comb(192, 12)


Q = np.array([inclusion(i) for i in range(1, 193)])
assert abs(Q.sum() - 12) < 1e-12


def source(name, seed):
    if name in MOVIES:
        lock = json.loads((ROOT / "study/volume_results/v52/archives.json").read_text())
        expected = next(r["tiles_sha256"] for r in lock if r["scene"] == name)
        data = np.load(ROOT / "data/v52" / f"{name}.npy", mmap_mode="r")
        assert data.shape == (401, 192, 1600) and data.dtype == np.uint16
        assert hashlib.sha256(data).hexdigest() == expected
        return data
    gen = np.random.Generator(np.random.PCG64(seed))
    data = np.empty((241, 192, 1), dtype=int)
    data[0, :, 0] = np.where(gen.uniform(size=192) < 0.5, 1750, 1000)
    for t in range(1, 241):
        hot = ((t - 1) // 30) % 4 if name == "moving" else 0
        chance = 0.5 if name == "null" else np.where(I % 16 // 4 == hot, 0.32, 0.008)
        previous = data[t - 1, :, 0]
        data[t, :, 0] = np.where(
            gen.uniform(size=192) < chance, 2750 - previous, previous
        )
    return data


def sentinel(x):
    a = x.astype(np.int32)
    a[a == 0] = -500
    return a


def features(age, rates, old):
    p = np.pad(rates.reshape(12, 16), 1)
    adj = p[:-2, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + p[2:, 1:-1]
    degree = 4 - np.isin(I % 16, (0, 15)).astype(int) - np.isin(I // 16, (0, 11))
    x = np.ones((192, 6))
    x[:, 1] = age / 8
    x[:, 2] = rates
    x[:, 3] = adj.ravel() / degree
    x[:, 4] = (old < 0).sum(1) / old.shape[1]
    x[:, 5] = age * rates
    return x


def verify(job):
    name, seed, cases = job
    frames = source(name, seed)
    extension = []
    for row in cases:
        action = int(row["action"])
        lottery = np.random.Generator(np.random.PCG64(action))
        reads = np.zeros((6, 192), dtype=int)
        rates = np.zeros((5, 192))
        gram = np.zeros((7, 6, 6))
        rhs = np.zeros((7, 6))
        trace = hashlib.sha256()
        sums = {}
        mixed_estimates = []
        for t in range(1, len(frames)):
            u = lottery.permutation(192)[:12]
            eligible = ~np.isin(I, u)
            actual = sentinel(frames[t])
            stats = {}
            proposed = []
            for i, arm in enumerate(ARMS):
                age = t - reads[i]
                old = sentinel(frames[reads[i], I])
                x = features(age, rates[i], old)

                def ranking(model, gram=gram, i=i, reads=reads, rhs=rhs, x=x):
                    values = x @ np.linalg.solve(
                        gram[model] + np.identity(6), rhs[model]
                    )
                    return np.lexsort((I, reads[i], -values))

                def mixed(rank, eligible=eligible, u=u):
                    return np.r_[u, rank[eligible[rank]][:12]]

                cost = np.minimum(abs(actual - old), 500).sum(1) / (500 * old.shape[1])

                def fit(index, tiles, cost=cost, gram=gram, rhs=rhs, x=x):
                    design = x[tiles]
                    gram[index] *= 0.95
                    rhs[index] *= 0.95
                    gram[index] += design.T @ design
                    rhs[index] += design.T @ cost[tiles]

                rank = ranking(i)
                if arm == "cycle":
                    chosen = I.reshape(8, 24)[(t - 1) % 8]
                elif arm == "greedy":
                    chosen = rank[:24]
                else:
                    chosen = mixed(rank)
                assert np.unique(chosen).size == len(chosen) == 24
                trace.update(bytes(chosen.astype(np.uint8)))
                if i == 0:
                    d = chosen[12:]
                    r, s = ranking(5), ranking(6)
                    a, b = mixed(r), mixed(s)
                    proposed = [a, b, r[:24], s[:24], rank[:24]]
                    stats["changed"] = len(set(a) - set(b))
                    for label, proposal in zip(
                        ("match_r", "match_s", "pure"), [a, b, rank[:24]]
                    ):
                        stats[label] = cost[~np.isin(I, proposal)].sum() / 192
                    stats["bias_r"] = cost[u].mean() - cost.mean()
                    stats["bias_s"] = cost[d].mean() - cost.mean()
                    stats["top_gap"] = (cost[s[:24]].sum() - cost[r[:24]].sum()) / 192
                    stats["estimate"] = (
                        cost[u[np.isin(u, s[:24])]].sum()
                        - cost[u[np.isin(u, r[:24])]].sum()
                    ) / 12
                    reads[5, d] = t
                    output = sentinel(frames[reads[5], I])
                    stats["withheld"] = (
                        np.minimum(abs(actual - output), 500).mean() / 500
                    )
                    # Post hoc. Neither the learner nor the locked CSV uses this estimate.
                    weights = Q[np.argsort(s)[u]] - Q[np.argsort(r)[u]]
                    mixed_estimates.append(weights @ cost[u] / 12)
                    fit(5, u)
                    fit(6, d)
                train = chosen[:12] if i == 1 else chosen[12:] if i == 2 else chosen
                fit(i, train)
                rates[i, chosen] = cost[chosen] / age[chosen]
                reads[i, chosen] = t
                stats[arm] = cost[reads[i] < t].sum() / 192
                stats[arm + "_old"] = np.count_nonzero(t - reads[i] >= 32) / 192
            for ids in proposed:
                trace.update(bytes(ids.astype(np.uint8)))
            for key, value in stats.items():
                sums[key] = sums.get(key, 0.0) + value
        assert row["trace"] == trace.hexdigest(), (name, action, "decision trace")
        assert int(row["steps"]) == len(frames) - 1
        assert set(row) == set(sums) | {"regime", "seed", "action", "steps", "trace"}
        for key, value in sums.items():
            assert abs(float(row[key]) - value / (len(frames) - 1)) < 1e-12, (
                name,
                action,
                key,
            )
        extension.append((name, np.mean(mixed_estimates)))
    return extension


def summary(rows):
    movies = []
    for group in (*MOVIES, *GEN, "mean"):
        sample = [r for r in rows if r["regime"] == group]
        if group == "mean":
            sample = movies
        data = {
            k: np.array([float(r[k]) for r in sample])
            for k in sample[0]
            if k not in ("regime", "seed", "action", "steps", "trace")
        }
        if group in MOVIES:
            movies.append({k: a.mean() for k, a in data.items()})
        print(group, " ".join(f"{k}={v.mean():.6f}" for k, v in data.items()))
        for left, right in [
            ("match_r", "match_s"),
            ("random", "selected"),
            ("all", "withheld"),
            ("all", "pure"),
        ]:
            d = data[left] - data[right]
            limits = ""
            if group in GEN:
                half = 2.022691 * d.std(ddof=1) / np.sqrt(len(d))
                limits = f"CI {d.mean() - half:.6f} {d.mean() + half:.6f}"
            if group == "mean":
                loo = (d.sum() - d) / 5
                limits = f"LOO {loo.min():.6f} {loo.max():.6f}"
            print(
                f"  {left}-{right} {d.mean():.6f} {limits} wins {sum(d < 0)}/{len(d)}"
            )


def main(out):
    with (out / "units.csv").open(newline="") as src:
        reader = csv.DictReader(src)
        rows = list(reader)
        assert len(reader.fieldnames) == len(set(reader.fieldnames))
    expected = {(m, 0, a) for m in MOVIES for a in range(6310, 6314)}
    for j, group in enumerate(GEN):
        for seed in range(73000 + 100 * j, 73040 + 100 * j):
            expected.add((group, seed, seed + 10000))
    assert len(rows) == len(expected)
    assert {(r["regime"], int(r["seed"]), int(r["action"])) for r in rows} == expected
    jobs = [
        (m, seed, [r for r in rows if r["regime"] == m and int(r["seed"]) == seed])
        for m, seed in sorted({(m, seed) for m, seed, _ in expected})
    ]
    with ProcessPoolExecutor(3) as pool:
        extension = [item for run in pool.map(verify, jobs) for item in run]
        assert len(extension) == len(rows)
    for group in ("recordings", *GEN):
        names = MOVIES if group == "recordings" else (group,)
        values = [v for name, v in extension if name in names]
        print(group, "post hoc mixed estimate", np.mean(values))
    print("Verified all", len(rows), "paired runs")
    summary(rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]))
