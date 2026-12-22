"""V38. Enclose a family of feedback responses to a specified delivery mask."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume import Geometry, Tunnel, choose

A = (5 / 6) ** 10
B = 0.05 * (1 - A)
START = np.array([0.6, 2.4, 1.8])
ANY = np.array([[0.0, -1.0, -1.0], [1.0, 1.0, 1.0]])
SIGNS = np.array([[-1.0], [1.0]])


def read3(r, k):
    return np.array([float(r[k + i]) for i in "xyz"])


def exact(x, v, r):
    a = read3(r, "a")
    for _ in range(10):
        v = (v + 0.2 * a) / 1.2
        x = x + 0.01 * v
    assert (
        np.max(abs(x - read3(r, "q"))) < 1e-10
        and np.max(abs(v - read3(r, "v"))) < 1e-10
    )
    return x, v


def actions(x, obs, memo, kernel, enumerate_cells):
    low = np.ceil(10 * x[0] - 0.5 - 1e-10).astype(int)
    high = np.floor(10 * x[1] + 0.5 + 1e-10).astype(int)
    n = int(np.prod(1 + high - low))
    assert n > 0
    if (
        n > (64 if enumerate_cells else 1)
        or np.any(low < [4, 0, 0])
        or np.any(high > [69, 47, 35])
    ):
        return ANY
    cmds = []
    for key in itertools.product(
        *(range(i, j + 1) for i, j in zip(low, high, strict=True))
    ):
        if key not in memo:
            a = key[0]
            d, _ = kernel.query(np.array(key), obs[a - 4 : a + 19])
            memo[key] = choose(d).copy()
        cmds.append(memo[key])
    return np.array([np.min(cmds, 0), np.max(cmds, 0)])


def compare(seed, reference, arm, case, rollback):
    world = Tunnel(seed, "moving")
    kernel = Geometry("rebuild")
    xn = xa = START
    vn = va = np.zeros(3)
    boxes = [
        (START + 0.001 * SIGNS, np.zeros((2, 3)), np.zeros((2, 3))) for _ in range(3)
    ]
    exposed = False
    for t, (ref, r) in enumerate(zip(reference, arm, strict=False)):
        if int(ref["contact"]) or int(r["contact"]):
            break
        assert int(ref["tick"]) == int(r["tick"]) == t and not int(ref["late"])
        late = int(r["late"])
        exposed |= bool(late)
        obs = world.step(t)
        memo = {}
        for pos, record in ((xn, ref), (xa, r)):
            cell = tuple(int(record[k]) for k in "xyz")
            assert max(abs(10 * pos - np.array(cell))) <= 0.5 + 1e-9
            cmd = actions(np.stack([np.array(cell) / 10] * 2), obs, memo, kernel, True)
            assert np.array_equal(cmd[0], read3(record, "p")) and np.array_equal(
                cmd[0], cmd[1]
            )
        xn, vn = exact(xn, vn, ref)
        xa, va = exact(xa, va, r)
        observed = max(abs(xn - xa))
        bounds = []
        for j, (x, v, u) in enumerate(boxes):
            if not late:
                u = ANY if j == 0 else actions(x, obs, memo, kernel, j == 2)
            x = x + B * v + (0.1 - B) * u + SIGNS * 1e-13
            v = A * v + (1 - A) * u + SIGNS * 1e-13
            for mid, box in [(xa, x), (va, v)]:
                assert np.all(mid >= box[0] - 1e-10) and np.all(mid <= box[1] + 1e-10)
            boxes[j] = (x, v, u)
            bounds.append(float(np.max(abs(x - xn))))
        assert (
            observed <= bounds[2] + 1e-9
            and bounds[2] <= bounds[1] + 1e-9
            and bounds[1] <= bounds[0] + 1e-9
        )
        yield [seed, case, rollback, t, late, int(exposed), observed, *bounds]


def main(out):
    out.mkdir(exist_ok=False, parents=True)
    keys = [
        "seed",
        "case",
        "rollback",
        "tick",
        "late",
        "exposed",
        "observed",
        "generic",
        "ambiguity",
        "reachable",
    ]
    stats = []
    with (
        gzip.open("volume_results/commit/trace.csv.gz", "rt") as f,
        gzip.open(out / "ticks.csv.gz", "wt", newline="") as w,
    ):
        writer = csv.writer(w, lineterminator="\n")
        writer.writerow(keys)
        groups = {
            (int(s), c, int(d)): list(g)
            for (s, c, m, d), g in itertools.groupby(
                csv.DictReader(f),
                lambda r: (r["seed"], r["case"], r["mode"], r["discard"]),
            )
            if m == "cache"
        }
        assert len(groups) == 768
        for case, d in itertools.product(["burst", "spaced"], range(2)):
            data = []
            eligible = 0
            total = 0
            for seed in range(12000, 12128):
                block = list(
                    compare(
                        seed, groups[seed, "intact", 0], groups[seed, case, d], case, d
                    )
                )
                writer.writerows(block)
                total += len(block)
                active = [r[6:] for r in block if r[5]]
                eligible += bool(active)
                data.extend(active)
            values = np.array(data)
            rec = {
                "case": case,
                "rollback": d,
                "all_ticks": total,
                "exposed_layouts": eligible,
                "ticks": len(data),
            }
            for k, v in zip(keys[6:], values.T, strict=True):
                rec[k] = int(np.sum(v <= 0.1 + 1e-10))
                rec[k + "_median_gap_m"] = np.median(v - values[:, 0])
            print(rec, flush=True)
            stats.append(rec)
    save(out / "summary.csv", stats)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]))
