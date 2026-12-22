import csv
import gzip
import hashlib
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume import Tunnel
from volume_dynamics import run_episode, scene
from volume_roi import ask_dense
from volume_transition import Transition

CASES = {"intact": 0, "burst": 1, "spaced": 10}
MODES = ["cache", "roi"]
N = 128


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    model = scene()
    rng = np.random.default_rng(60437)
    gold = {}
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=4) as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "seed",
                "phase",
                "case",
                "mode",
                "discard",
                "tick",
                "x",
                "y",
                "z",
                "px",
                "py",
                "pz",
                "ax",
                "ay",
                "az",
                "late",
                "built",
                "qx",
                "qy",
                "qz",
                "vx",
                "vy",
                "vz",
                "contact",
                "goal",
                "digest",
            ]
        )
        for seed in range(12000, 12000 + N):
            phase = int(rng.integers(60))
            world = Tunnel(seed, "moving")
            for case, stride in CASES.items():
                for mode in MODES:
                    for discard in [0, 1]:
                        c = Transition(stride, phase, mode)
                        a = run_episode(
                            model,
                            seed,
                            mode,
                            0,
                            "coast",
                            intervention=c,
                            rollback=discard,
                        )
                        b = run_episode(
                            model,
                            seed,
                            "rebuild",
                            0,
                            "coast",
                            forced=[r[10] for r in a],
                        )
                        for r, v in zip(a, b, strict=True):
                            assert r[:11] == v[:11] and r[13:] == v[13:]
                            t, x, y, z = r[:4]
                            key = seed, t, x, y, z
                            if key not in gold:
                                d = ask_dense(world.step(t)[x - 4 : x + 19], [x, y, z])
                                gold[key] = hashlib.blake2b(
                                    d, digest_size=16
                                ).hexdigest()
                            assert gold[key] == r[-1]
                            w.writerow(
                                [seed, phase, case, mode, discard, *r[:11], *r[12:]]
                            )
    print("V11 dense states", len(gold), flush=True)
    summary(out, out)


def summary(src, out):
    rng = np.random.default_rng(60437)
    records = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in range(12000, 12000 + N):
            phase = int(rng.integers(60))
            for c, stride in CASES.items():
                trigger = (
                    {1 + (phase + j * stride) % 60 for j in range(6)}
                    if stride
                    else set()
                )
                for m in MODES:
                    for discard in (0, 1):
                        frontier = previous = late = changed = old = 0
                        locked = False
                        last = (0, 0, 0)
                        for t in range(95):
                            r = next(it)
                            assert [
                                r[k]
                                for k in (
                                    "seed",
                                    "phase",
                                    "case",
                                    "mode",
                                    "discard",
                                    "tick",
                                )
                            ] == list(map(str, [s, phase, c, m, discard, t]))
                            x, y, n, l, h, g = (
                                int(r[k])
                                for k in ("x", "y", "built", "late", "contact", "goal")
                            )
                            tag = (1 if y >= 24 else 46) if t in trigger else 0
                            assert l == int(bool(t and n > 4)) and (
                                not t or old <= x <= old + 1
                            )
                            if not t:
                                assert x == 6 and n == 23
                            elif not discard and m == "cache":
                                assert l == int(previous != tag)
                            if t and discard and x - frontier >= 5:
                                locked = True
                            if locked:
                                assert l and n >= min(23, x - frontier)
                            if not l or not discard:
                                frontier = x
                            previous = tag
                            old = x
                            p = tuple(int(r[k]) for k in ("px", "py", "pz"))
                            a = tuple(int(r[k]) for k in ("ax", "ay", "az"))
                            assert a == (last if l else p)
                            last = a
                            late += l
                            changed += p != a
                            if h or g:
                                break
                        records.append(
                            {
                                "seed": s,
                                "case": c,
                                "mode": m,
                                "discard": discard,
                                "ticks": t + 1,
                                "late": late,
                                "effective": changed,
                                "frontier": int(locked),
                                "end_late": l,
                                "contact": h,
                                "goal": g,
                            }
                        )
        assert next(it, None) is None
    save(out / "episodes.csv", records)
    totals = []
    d = {}
    for case in CASES:
        for m in MODES:
            for j in [0, 1]:
                a = [
                    r
                    for r in records
                    if (r["case"], r["mode"], r["discard"]) == (case, m, j)
                ]
                totals.append(
                    {
                        "case": case,
                        "mode": m,
                        "discard": j,
                        **{k: sum(r[k] for r in a) for k in list(a[0])[4:]},
                    }
                )
                if m == "cache":
                    d[case, j] = np.array([r["contact"] for r in a])
    save(out / "summary.csv", totals)
    boot = np.random.default_rng(3082).integers(N, size=(10000, N))
    diffs = [d["burst", j] - d["spaced", j] for j in [0, 1]]
    tests = []
    for name, v in zip(
        ["commit", "discard", "interaction"], [*diffs, diffs[1] - diffs[0]], strict=True
    ):
        lo, hi = np.percentile(v[boot].mean(1), [2.5, 97.5])
        tests.append(
            {
                "contrast": name,
                "mean": v.mean(),
                "lo": lo,
                "hi": hi,
                "positive": int((v > 0).sum()),
                "negative": int((v < 0).sum()),
            }
        )
    save(out / "tests.csv", tests)
    print(
        (out / "summary.csv").read_text(), (out / "tests.csv").read_text(), flush=True
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    run(Path(sys.argv[1]))
