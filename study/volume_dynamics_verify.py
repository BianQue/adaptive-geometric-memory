import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

import mujoco as mj
import numpy as np

from planner_run import save
from volume_dynamics import run_episode, scene


def verify(src, out):
    if not __debug__:
        raise RuntimeError("enable assertions")
    out.mkdir(exist_ok=True, parents=True)
    model = scene()
    stats = {}
    events = 0
    with (
        (src / "episodes.csv").open() as f,
        gzip.open(src / "steps.csv.gz", "rt") as log,
    ):
        episodes = list(csv.DictReader(f))
        it = csv.reader(log)
        next(it)
        for r in episodes:
            s, p, u, fb, m = list(r.values())[:5]
            u = int(u)
            key = (u, fb, m, int(p), int(s))
            assert key not in stats
            n = int(r["ticks"])
            record = [next(it) for _ in range(n)]
            assert all(v[:5] == list(r.values())[:5] for v in record)
            late = [int(v[15]) for v in record]
            assert all(
                int(v[15]) == int(bool(u and int(v[16]) > u * 1000)) for v in record
            )
            data = run_episode(model, int(s), m, u, fb, late)
            assert n == len(data)
            for a, b in zip(record, data):
                assert list(map(int, a[5:16])) == b[:11] and int(a[17]) == b[12]
                assert np.max(np.abs(np.array(a[18:24], float) - b[13:19])) < 1e-10
                assert list(map(int, a[24:26])) == b[19:21] and a[26] == b[-1]
            goal = int(r["goal"])
            contact = int(r["contact"])
            missed = sum(late)
            ns = sum(int(v[16]) for v in record)
            x = float(r["final_x"])
            assert (
                (contact, goal) == tuple(data[-1][19:21])
                and missed == int(r["missed"])
                and ns == int(r["ns"])
                and abs(x - data[-1][13]) < 1e-10
            )
            stats[key] = [goal, contact, x >= 1.6, n, missed, ns / 1e6, x]
            events += n
        assert next(it, None) is None
    assert len(stats) == 1440
    rng = np.random.default_rng(213)
    results = []
    tests = []
    for u, fb in [
        (0, "brake"),
        (100, "brake"),
        (100, "coast"),
        (130, "brake"),
        (130, "coast"),
        (1000, "brake"),
    ]:
        metrics = {}
        for m in ("cache", "rebuild"):
            a = np.array(
                [
                    [stats[u, fb, m, p, s] for s in range(2200, 2224)]
                    for p in range(1, 6)
                ]
            )
            metrics[m] = a.mean(0)
            g, c, b, t, miss, ms, x = a.sum(1).T
            results.append(
                {
                    "us": u,
                    "fallback": fb,
                    "mode": m,
                    "goal": int(g.sum()),
                    "contact": int(c.sum()),
                    "timeout": int(120 - g.sum() - c.sum()),
                    "one_m": int(b.sum()),
                    "miss_rate": miss.sum() / t.sum(),
                    "x_mean": x.sum() / 120,
                    "goal_min": int(g.min()),
                    "goal_max": int(g.max()),
                    "decision_ms": np.median(ms),
                    "min_ms": ms.min(),
                    "max_ms": ms.max(),
                }
            )
        for j, label in enumerate(["goal", "contact"]):
            d = (metrics["cache"] - metrics["rebuild"])[:, j]
            lo, hi = np.percentile(rng.choice(d, (10000, 24)).mean(1), [2.5, 97.5])
            tests.append(
                {
                    "us": u,
                    "fallback": fb,
                    "metric": label,
                    "mean": d.mean(),
                    "lo": lo,
                    "hi": hi,
                }
            )
    save(out / "summary.csv", results)
    save(out / "tests.csv", tests)
    manifest = {
        "mujoco": mj.__version__,
        "episodes": len(episodes),
        "ticks": events,
        "sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (
                src / "episodes.csv",
                src / "steps.csv.gz",
                out / "summary.csv",
                out / "tests.csv",
            )
        },
    }
    (out / "verified.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(manifest)


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
