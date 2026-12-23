"""Compare label sources on a fixed logged depth state (privileged replay)."""

import csv
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import convolve

from depth_stream import TUM, read_movie
from motion_blocks import KERNEL, Policy, losses
from v37 import save


def probe(scene, reference):
    frames, keys, _manifest = read_movie(scene)
    tiles = (
        frames.reshape(len(keys), 12, 40, 16, 40)
        .transpose(0, 1, 3, 2, 4)
        .reshape(len(keys), 192, 1600)
    )
    learner = Policy("learn", tiles[0])
    rng = [np.random.default_rng(i) for i in range(4300, 4316)]
    gram = np.zeros((17, 6, 6))
    rhs = np.zeros((17, 6))
    allids = np.arange(192)
    seen = np.zeros(192, bool)
    rows = []
    neighbours = convolve(np.ones((12, 16)), KERNEL, mode="constant")
    for t, frame in enumerate(tiles[1:], 1):
        age = t - learner.last
        rate = learner.rate
        adj = (
            convolve(rate.reshape(12, 16), KERNEL, mode="constant") / neighbours
        ).ravel()
        x = np.column_stack(
            (np.ones(192), age / 8, rate, adj, (learner.cache == 0).mean(1), age * rate)
        )
        ids, train = learner.choose(t)
        assert np.array_equal(train, x[ids]) and list(ids) == list(
            map(int, reference[t]["selected"].split())
        )
        seen[ids] = True
        plans = []
        for g, h in zip(gram, rhs):
            scores = x @ np.linalg.solve(g + np.eye(6), h)
            plans.append(np.lexsort((allids, -age, -scores))[:24])
        assert np.array_equal(plans[0], ids)
        samples = [ids] + [r.choice(192, 24, replace=False) for r in rng]
        costs = losses(frame, learner.cache)[0]
        residual = costs / 800000
        for k, (sample, plan) in enumerate(zip(samples, plans)):
            gram[k] = 0.95 * gram[k] + x[sample].T @ x[sample]
            rhs[k] = 0.95 * rhs[k] + x[sample].T @ residual[sample]
            cost = int(costs.sum() - costs[plan].sum())
            if k == 0:
                assert cost == int(reference[t]["cost"])
            rows.append(
                {
                    "scene": scene,
                    "t": t,
                    "rep": k,
                    "source": "chosen" if k == 0 else "uniform",
                    "labels": " ".join(map(str, sample)),
                    "proposed": " ".join(map(str, plan)),
                    "extra": len(set(sample) - set(ids)),
                    "cost": cost,
                }
            )
        learner.update(t, ids, train, frame[ids])
        assert np.array_equal(gram[0], learner.G) and np.array_equal(rhs[0], learner.h)
    scores = []
    for k in range(17):
        block = [r for r in rows if r["rep"] == k and r["t"] >= 2]
        new = set()
        for row in block:
            new.update(map(int, row["proposed"].split()))
        scores.append(
            {
                "scene": scene,
                "rep": k,
                "loss": np.mean([r["cost"] for r in block]) / (192 * 800000),
                "unseen_proposed": sum(not seen[i] for i in new),
                "extra_labels": sum(r["extra"] for r in rows if r["rep"] == k),
            }
        )
    vals = np.array([r["loss"] for r in scores[1:]])
    return (
        rows,
        scores,
        {
            "scene": scene,
            "greedy": scores[0]["loss"],
            "uniform": vals.mean(),
            "delta": vals.mean() - scores[0]["loss"],
            "minimum": vals.min(),
            "maximum": vals.max(),
            "starved": int(sum(~seen)),
            "proposed_mean": np.mean([r["unseen_proposed"] for r in scores[1:]]),
            "better": int(sum(vals < scores[0]["loss"])),
        },
    )


def main(out):
    out.mkdir(exist_ok=False, parents=True)
    ticks = []
    summary = []
    runs = []
    with Path("volume_results/motion_blocks/ticks.csv").open() as f:
        ref = [r for r in csv.DictReader(f) if r["mode"] == "learn"]
    for name in TUM:
        rows, scores, record = probe(
            name, {int(r["t"]): r for r in ref if r["scene"] == name}
        )
        print(record, flush=True)
        ticks.extend(rows)
        runs.extend(scores)
        summary.append(record)
    for file, results in [("ticks", ticks), ("summary", summary), ("runs", runs)]:
        save(out / (file + ".csv"), results)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]))
