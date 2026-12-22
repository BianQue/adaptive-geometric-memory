"""Independent raw-frame audit. No experiment, policy or loss helpers imported."""

import csv
import hashlib
import io
import json
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

LOCK = Path("volume_results/v52")
RAW = Path("data/v52")
ARMS = ("greedy", "uniform4", "uniform8", "oldest12", "cyclic", "random")


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def raw(rec):
    scene = rec["scene"]
    path = RAW / (scene + ".tgz")
    assert path.stat().st_size == rec["bytes"]
    with path.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == rec["sha256"]
    rows = [r for r in table(LOCK / "inputs.csv") if r["scene"] == scene]
    lookup = {r["member"]: r for r in rows}
    frames = np.empty((401, 192, 1600), np.uint16)
    keys = []
    with tarfile.open(path, "r|gz") as arc:
        for item in arc:
            p = Path(item.name)
            if p.parent.name != "depth" or p.suffix != ".png":
                continue
            seconds, frac = p.stem.split(".")
            us = int(seconds) * 1000000 + int(frac.ljust(6, "0"))
            keys.append(us)
            if item.name in lookup:
                r = lookup.pop(item.name)
                b = arc.extractfile(item).read()
                assert hashlib.sha256(b).hexdigest() == r["sha256"] and us == int(
                    r["us"]
                )
                img = np.array(Image.open(io.BytesIO(b)))
                assert img.dtype == np.uint16 and img.shape == (480, 640)
                frames[int(r["t"])] = (
                    np.stack(
                        [
                            img[y : y + 40, x : x + 40].ravel()
                            for y in range(0, 480, 40)
                            for x in range(0, 640, 40)
                        ]
                    )
                    // 5
                )
    assert len(keys) == rec["frames"] == len(set(keys)) and not lookup
    assert [int(r["us"]) for r in rows] == sorted(keys)[:401]
    assert [int(r["t"]) for r in rows] == list(range(401))
    assert hashlib.sha256(frames).hexdigest() == rec["tiles_sha256"]
    # Missing depth maps to a sentinel at least one cap away from any valid depth.
    z = frames.astype(np.int16)
    z[z == 0] = -500
    return z


def audit_episode(z, arm, seed, selected, labels, stats):
    assert selected.shape == labels.shape == (400, 24) and stats.shape == (400, 5)
    assert selected.dtype == np.uint8 and labels.dtype == stats.dtype == np.int32
    rng = np.random.Generator(np.random.PCG64(seed))
    last = np.zeros(192, int)
    rate = np.zeros(192)
    missing = (z[0] == -500).mean(1)
    g, h = np.zeros((6, 6)), np.zeros(6)
    degree = np.full((12, 16), 4)
    degree[[0, -1]] -= 1
    degree[:, [0, -1]] -= 1
    ids = np.arange(192)
    for t, (choice, residual, row) in enumerate(
        zip(selected, labels, stats, strict=True), 1
    ):
        j = choice.astype(int)
        assert len(set(j)) == 24 and max(j) < 192
        age = t - last
        pad = np.pad(rate.reshape(12, 16), 1)
        nbr = (pad[:-2, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:] + pad[2:, 1:-1]) / degree
        x = np.stack(
            [np.ones(192), age / 8, rate, nbr.ravel(), missing, age * rate], axis=1
        )
        if arm == "cyclic":
            plan = np.arange(24) + ((t - 1) * 24) % 192
        elif arm == "random":
            plan = rng.choice(192, 24, replace=False)
        else:
            scores = x @ np.linalg.solve(np.eye(6) + g, h)
            order = sorted(range(192), key=lambda k: (-scores[k], last[k], k))
            if arm == "oldest12":
                guard = sorted(range(192), key=last.__getitem__)[:12]
                plan = guard + [k for k in order if k not in guard][:12]
            elif arm == "greedy":
                plan = order[:24]
            else:
                n = 4 if arm == "uniform4" else 8
                best = order[: 24 - n]
                remaining = [k for k in range(192) if k not in best]
                plan = best + rng.choice(remaining, n, replace=False).tolist()
        assert np.array_equal(plan, j), (arm, seed, t, plan, j)
        pre = z[last[j], j]
        y = np.abs(z[t, j] - pre).clip(max=500).sum(1)
        assert np.array_equal(y, residual)
        g = 0.95 * g + x[j].T @ x[j]
        h = 0.95 * h + x[j].T @ (y / 800000)
        rate[j] = (y / 800000) / age[j]
        missing[j] = (z[t, j] == -500).mean(1)
        last[j] = t
        recon = z[last, ids]
        loss = np.abs(z[t] - recon).clip(max=500).sum()
        flips = np.count_nonzero((z[t] < 0) != (recon < 0))
        assert list(row) == [
            loss,
            flips,
            t - min(last),
            sum(last <= t - 32),
            sum(last == 0),
        ], (arm, seed, t)
    assert arm != "cyclic" or stats[:, 2].max() == 7
    assert arm != "oldest12" or stats[:, 2].max() <= 15
    return (
        stats[:, 0].sum() / (400 * 192 * 1600 * 500),
        stats[200:, 0].sum() / (200 * 192 * 1600 * 500),
        stats[:, 1].sum() / (400 * 192 * 1600),
        stats[:, 3].sum() / (400 * 192),
        max(stats[:, 2]),
        stats[-1, 4],
    )


FIELDS = ("loss", "late", "mismatch", "stale32", "peak", "never")


def equal(row, values):
    for field, v in values.items():
        assert abs(float(row[field]) - v) < 1e-12, (row, field, v)


def check_scene(job):
    rec, out = job
    scene = rec["scene"]
    z = raw(rec)
    values = {}
    with np.load(out / (scene + ".npz")) as data:
        assert len(data.files) == 81
        for arm in ARMS:
            for seed in (
                range(5200, 5208) if arm in ("uniform4", "uniform8", "random") else [0]
            ):
                trace = [
                    data[f"{arm}_{seed}_{name}"] for name in ("ids", "labels", "stats")
                ]
                values[scene, arm, seed] = audit_episode(z, arm, seed, *trace)
    print(scene, len(values) * 400, "decisions checked", flush=True)
    return values


def audit(out):
    records = json.loads((LOCK / "archives.json").read_text())
    assert [r["scene"] for r in records] == [
        "xyz",
        "rpy",
        "360",
        "desk2",
        "floor",
        "room",
    ]
    assert all("excluded" not in r for r in records)
    scenes = [r["scene"] for r in records]
    prior = {
        row["sha256"]
        for folder in ("motion_blocks", "coverage_check", "voxel_service")
        for row in table(LOCK.parent / folder / "inputs.csv")
    }
    images = table(LOCK / "inputs.csv")
    hashes = {r["sha256"] for r in images}
    assert len(hashes) == len(images) == 401 * len(scenes) and not prior.intersection(
        hashes
    )
    with ProcessPoolExecutor(3) as pool:
        runs = {
            k: v
            for batch in pool.map(check_scene, [(r, out) for r in records])
            for k, v in batch.items()
        }
    seen = set()
    for row in table(out / "runs.csv"):
        key = row["scene"], row["arm"], int(row["seed"])
        assert key not in seen
        seen.add(key)
        equal(row, dict(zip(FIELDS, runs[key], strict=True)))
    assert seen == set(runs)
    means = {}
    for filename in ("summary.csv", "overall.csv"):
        rows = table(out / filename)
        groups = scenes if filename == "summary.csv" else [None]
        assert len(rows) == len(ARMS) * len(groups)
        for scene in groups:
            for arm in ARMS:
                (row,) = [
                    r for r in rows if r["arm"] == arm and r.get("scene") == scene
                ]
                vals = np.array(
                    [
                        v
                        for (s, a, _), v in runs.items()
                        if (scene is None or scene == s) and arm == a
                    ]
                )
                equal(row, dict(zip(FIELDS, vals.mean(0), strict=True)))
                equal(
                    row, {"worst_age": max(vals[:, 4]), "worst_never": max(vals[:, 5])}
                )
                if scene is not None:
                    equal(row, {"low": min(vals[:, 0]), "high": max(vals[:, 0])})
                    means[scene, arm] = vals[:, 0].mean()
    report = json.loads((out / "decision.json").read_text())
    assert (
        report["recordings"] == len(scenes)
        and report["runs"] == len(runs)
        and report["steps"] == len(runs) * 400
    )
    paired = table(out / "paired.csv")
    assert sorted(r["scene"] for r in paired) == sorted(scenes)
    passed = len(scenes) >= 4
    for arm in ("greedy", "cyclic"):
        d = []
        for r in paired:
            s = r["scene"]
            d.append(means[s, "uniform8"] - means[s, arm])
            equal(r, {arm: d[-1]})
        loo = [np.mean(d[:i] + d[i + 1 :]) for i in range(len(d))]
        equal(report[arm], {"wins": sum(x < 0 for x in d), "mean": np.mean(d)})
        np.testing.assert_allclose(
            report[arm]["loo"], [min(loo), max(loo)], atol=1e-12, rtol=0
        )
        passed &= bool(max(d) < 0)
    assert report["pass"] == passed
    print(
        "verified",
        len(hashes),
        "source frames,",
        len(runs) * 400 * 24,
        "labels, all steps and summaries",
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit(Path(sys.argv[1]))
