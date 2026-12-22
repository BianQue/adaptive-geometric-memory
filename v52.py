"""Autonomous 24-of-192 feedback replay. See V52.md for the locked design."""

import csv
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import convolve

from motion_blocks import KERNEL, Policy, losses
from v52_inputs import LOCK, ROOT

ARMS = {
    "greedy": 0,
    "uniform4": 4,
    "uniform8": 8,
    "oldest12": 0,
    "cyclic": 0,
    "random": 24,
}
IDS = np.arange(192)
DEGREE = convolve(np.ones((12, 16)), KERNEL, mode="constant").ravel()
METRICS = ("loss", "late", "mismatch", "stale32", "peak", "never")


def choose(p, t, arm, rng):
    count = ARMS[arm]
    if not count:
        return p.choose(t, 12 if arm == "oldest12" else 0)
    age = t - p.last
    adj = convolve(p.rate.reshape(12, 16), KERNEL, mode="constant").ravel() / DEGREE
    x = np.column_stack(
        (np.ones(192), age / 8, p.rate, adj, (p.cache == 0).mean(1), age * p.rate)
    )
    score = x @ np.linalg.solve(p.G + np.eye(6), p.h)
    best = np.lexsort((IDS, -age, -score))[: 24 - count]
    sample = rng.choice(np.setdiff1d(IDS, best), count, replace=False)
    selected = np.concatenate((best, sample))
    return selected, x[selected]


def episode(frames, arm, seed):
    p = Policy("cyclic" if arm == "cyclic" else "learn", frames[0])
    rng = np.random.default_rng(seed)
    selected = np.empty((400, 24), np.uint8)
    labels = np.empty((400, 24), np.int32)
    stats = np.empty((400, 5), np.int32)
    for i in range(400):
        t = i + 1
        ids, x = choose(p, t, arm, rng)
        assert len(set(ids)) == len(ids) == 24
        new = frames[t, ids]
        selected[i] = ids
        labels[i] = losses(new, p.cache[ids])[0]
        p.update(t, ids, x, new)
        # The scorer runs only after the learner commits its update.
        cost, flips, _ = losses(frames[t], p.cache)
        assert not cost[ids].any()
        age = t - p.last
        stats[i] = cost.sum(), flips, age.max(), (age >= 32).sum(), (p.last == 0).sum()
    return selected, labels, stats


def replay(job):
    rec, out = job
    scene = rec["scene"]
    frames = np.load(ROOT / f"{scene}.npy", mmap_mode="r")
    assert hashlib.sha256(frames).hexdigest() == rec["tiles_sha256"]
    rows = []
    traces = {}
    for arm, count in ARMS.items():
        for seed in range(5200, 5208) if count else [0]:
            ids, y, stats = episode(frames, arm, seed)
            key = f"{arm}_{seed}"
            traces.update(
                {key + "_ids": ids, key + "_labels": y, key + "_stats": stats}
            )
            cost, flips, peak, old, never = stats.T
            rows.append(
                {
                    "scene": scene,
                    "arm": arm,
                    "seed": seed,
                    "loss": cost.mean() / 153600000,
                    "late": cost[200:].mean() / 153600000,
                    "mismatch": flips.mean() / 307200,
                    "stale32": old.mean() / 192,
                    "peak": int(peak.max()),
                    "never": int(never[-1]),
                }
            )
    np.savez_compressed(out / f"{scene}.npz", **traces)
    print(scene, len(rows), "runs", flush=True)
    return rows


def save(path, rows):
    with path.open("w", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    records = [
        r
        for r in json.loads((LOCK / "archives.json").read_text())
        if "excluded" not in r
    ]
    with ProcessPoolExecutor(3) as pool:
        runs = [
            r for batch in pool.map(replay, [(r, out) for r in records]) for r in batch
        ]
    save(out / "runs.csv", runs)
    summary, paired = [], []
    for rec in records:
        scene = rec["scene"]
        means = {}
        for arm in ARMS:
            rows = [r for r in runs if r["scene"] == scene and r["arm"] == arm]
            loss = [r["loss"] for r in rows]
            means[arm] = np.mean(loss)
            stats = {k: np.mean([r[k] for r in rows]) for k in METRICS}
            summary.append(
                dict(
                    scene=scene,
                    arm=arm,
                    **stats,
                    low=min(loss),
                    high=max(loss),
                    worst_age=max(r["peak"] for r in rows),
                    worst_never=max(r["never"] for r in rows),
                )
            )
        paired.append(
            dict(
                scene=scene,
                **{a: means["uniform8"] - means[a] for a in ("greedy", "cyclic")},
            )
        )
    save(out / "summary.csv", summary)
    save(out / "paired.csv", paired)
    overall = []
    for arm in ARMS:
        rows = [r for r in summary if r["arm"] == arm]
        overall.append(
            dict(
                arm=arm,
                **{k: np.mean([r[k] for r in rows]) for k in METRICS},
                worst_age=max(r["worst_age"] for r in rows),
                worst_never=max(r["worst_never"] for r in rows),
            )
        )
    save(out / "overall.csv", overall)
    report = {
        "recordings": len(records),
        "runs": len(runs),
        "steps": 400 * len(runs),
        "pass": len(records) >= 4,
    }
    for arm in ("greedy", "cyclic"):
        d = np.array([r[arm] for r in paired])
        loo = (d.sum() - d) / (len(d) - 1) if len(d) > 1 else None
        report[arm] = {
            "mean": d.mean(),
            "wins": int((d < 0).sum()),
            "loo": None if loo is None else [loo.min(), loo.max()],
        }
        report["pass"] &= bool((d < 0).all())
    (out / "decision.json").write_text(
        json.dumps(report, indent=2) + "\n", newline="\n"
    )
    print(report)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]))
