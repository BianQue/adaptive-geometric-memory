"""V39. Keep the initial offset fixed across time, splitting only at delivered decisions."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from replan_tube import START, A, B, read3
from volume import Geometry, Tunnel, choose

ROOT = Path("volume_results")
EPS = 1e-11


def propagate(parts, late, mask, solver, compress, saved):
    memo = {}
    out = []
    for lo, hi, x, v, last in parts:
        if late:
            splits = [(lo, hi, last)]
        else:
            a = np.ceil((x + lo - EPS) * 10 - 0.5).astype(int)
            b = np.floor((x + hi + EPS) * 10 + 0.5).astype(int)
            if np.any(a < [4, 0, 0]) or np.any(b > [69, 47, 35]):
                return []
            splits = []
            for key in itertools.product(
                *(range(u, w + 1) for u, w in zip(a, b, strict=True))
            ):
                centre = np.array(key) / 10
                left = np.maximum(lo, centre - 0.05 - x - EPS)
                right = np.minimum(hi, centre + 0.05 - x + EPS)
                if (left > right).any():
                    continue
                if key not in memo:
                    i = key[0]
                    dist, _ = solver.query(np.array(key), mask[i - 4 : i + 19])
                    memo[key] = choose(dist).copy()
                splits.append((left, right, memo[key]))
            assert splits
            if (
                compress
                and len(splits) > 1
                and all(np.array_equal(action, splits[0][2]) for _, _, action in splits)
            ):
                saved[0] += len(splits) - 1
                splits = [(lo, hi, splits[0][2])]
        for l, h, u in splits:
            out.append((l, h, x + B * v + (0.1 - B) * u, A * v + (1 - A) * u, u))
            if len(out) > 128:
                return []
    return out


def main(out, compress=False):
    out.mkdir(parents=True, exist_ok=False)
    with gzip.open(ROOT / "commit/trace.csv.gz", "rt") as f:
        groups = {
            (int(s), c, int(d)): list(g)
            for (s, c, m, d), g in itertools.groupby(
                csv.DictReader(f),
                lambda r: (r["seed"], r["case"], r["mode"], r["discard"]),
            )
            if m == "cache"
        }
    totals = []
    with (
        gzip.open(ROOT / "v38/ticks.csv.gz", "rt") as src,
        gzip.open(out / "ticks.csv.gz", "wt", newline="") as dst,
    ):
        old = csv.DictReader(src)
        w = csv.writer(dst, lineterminator="\n")
        w.writerow(
            [
                "seed",
                "case",
                "rollback",
                "tick",
                "exposed",
                "branches",
                "observed",
                "box",
                "split",
            ]
        )
        for c, d in itertools.product(["burst", "spaced"], range(2)):
            saved = [0]
            active = []
            fallback = 0
            peak = 0
            for s in range(12000, 12128):
                world = Tunnel(s, "moving")
                solver = Geometry("rebuild")
                delta = np.full(3, 0.001)
                parts = [(-delta, delta, START, np.zeros(3), np.zeros(3))]
                for t, (n, r) in enumerate(
                    zip(groups[s, "intact", 0], groups[s, c, d], strict=False)
                ):
                    if int(n["contact"]) or int(r["contact"]):
                        break
                    v = next(old)
                    assert (s, c, d, t) == (
                        int(v["seed"]),
                        v["case"],
                        int(v["rollback"]),
                        int(v["tick"]),
                    )
                    p = read3(n, "q")
                    q = read3(r, "q")
                    actual = float(v["observed"])
                    upper = float(v["reachable"])
                    assert abs(max(abs(p - q)) - actual) < 1e-9
                    if parts:
                        parts = propagate(
                            parts,
                            int(r["late"]),
                            world.step(t),
                            solver,
                            compress,
                            saved,
                        )
                        if not parts:
                            fallback += 1
                    bound = upper
                    if parts:
                        peak = max(peak, len(parts))
                        velocity = read3(r, "v")
                        assert any(
                            np.all(lo <= 0)
                            and np.all(hi >= 0)
                            and max(abs(x - q)) < 1e-9
                            and max(abs(y - velocity)) < 1e-9
                            for lo, hi, x, y, _ in parts
                        )
                        tight = max(
                            float(np.max(np.abs(x + z - p)))
                            for l, h, x, _, _ in parts
                            for z in (l, h)
                        )
                        bound = min(upper, tight + EPS)
                    assert bound + 1e-10 >= actual
                    if int(v["exposed"]):
                        active.append([actual, upper, bound])
                    w.writerow(
                        [s, c, d, t, v["exposed"], len(parts), actual, upper, bound]
                    )
            obs, box, result = np.array(active).T
            rec = {
                "case": c,
                "rollback": d,
                "ticks": len(obs),
                "observed": int(sum(obs <= 0.1 + 1e-10)),
                "box": int(sum(box <= 0.1 + 1e-10)),
                "split": int(sum(result <= 0.1 + 1e-10)),
                "median_gap_m": np.median(result - obs),
                "max_parts": peak,
                "fallback_layouts": fallback,
            }
            if compress:
                rec["avoided_splits"] = saved[0]
            print(rec, flush=True)
            totals.append(rec)
        assert next(old, None) is None
    save(out / "summary.csv", totals)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]), "--compress" in sys.argv)
