"""V12 bounds physical transform calls; dense diagnostics run only after actuation."""

import csv
import gzip
import hashlib
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume import UNIQUE, Tunnel, distance
from volume_clock import Edits
from volume_dynamics import run_episode, scene
from volume_roi import ask_dense

CASES = ("intact", "burst", "spaced")
MODES = ("discard", "front", "rear")
SEEDS = range(14000, 14128)


class Partial:
    def __init__(self, mode):
        self.mode = mode
        self.snap = {}
        self.field = np.zeros((88, 48, 36), np.uint8)
        self.log = []

    def query(self, pos, obs):
        x = pos[0]
        start = x - 4
        dirty = [
            j
            for j, v in enumerate(obs, start)
            if j not in self.snap or not np.array_equal(self.snap[j], v)
        ]
        miss = bool(self.log and len(dirty) > 4)
        selected = (
            dirty
            if not miss
            else {"front": dirty[-4:], "rear": dirty[:4], "discard": []}[self.mode]
        )
        mask = 0
        for j in selected:
            v = obs[j - start].copy()
            self.field[j] = distance(v)
            self.snap[j] = v
            mask |= 1 << int(j - start)
        self.log.append((len(dirty), mask))
        if miss:
            return None, len(selected)
        q = UNIQUE + pos
        ok = (q[:, 1] > 0) & (q[:, 1] < 47) & (q[:, 2] > 0) & (q[:, 2] < 35)
        a, b, c = q[ok].T
        dx = np.arange(-5, 6)[:, None]
        out = np.zeros(len(q), np.uint8)
        out[ok] = (self.field[a + dx, b, c] + dx * dx).min(0)
        return out, len(selected)


def run(out, versions=False):
    if versions:
        import volume_versions as vv
    out.mkdir(parents=True, exist_ok=False)
    model = scene()
    rng = np.random.default_rng(12742 if versions else 74019)
    gold = {}
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=4) as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "seed",
                "phase",
                "case",
                "mode",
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
                "dirty",
                "mask",
                *(["comparisons", "slots", "reuse"] if versions else []),
            ]
        )
        for seed in vv.SEEDS if versions else SEEDS:
            phase = int(rng.integers(60))
            world = Tunnel(seed, "moving")
            for case in CASES:
                for mode in vv.MODES if versions else MODES:
                    policy = vv.Versions(mode) if versions else Partial(mode)
                    a = run_episode(
                        model,
                        seed,
                        "cache",
                        0,
                        "coast",
                        intervention=Edits(case, phase),
                        scheduler=policy,
                    )
                    if versions and mode in ("discard", "front"):
                        check = run_episode(
                            model,
                            seed,
                            "cache",
                            0,
                            "coast",
                            intervention=Edits(case, phase),
                            scheduler=Partial(mode),
                        )
                        assert all(
                            r[:11] == v[:11] and r[12:] == v[12:]
                            for r, v in zip(a, check, strict=True)
                        )
                    b = run_episode(
                        model, seed, "rebuild", 0, "coast", forced=[r[10] for r in a]
                    )
                    for r, v, meta in zip(a, b, policy.log, strict=True):
                        assert (
                            r[:4] == v[:4]
                            and r[7:11] == v[7:11]
                            and r[13:21] == v[13:21]
                        )
                        if not r[10]:
                            assert r[-1] == v[-1] and r[4:7] == v[4:7]
                        else:
                            assert r[-1] is None and r[4:7] == [None] * 3
                        t, x, y, z = r[:4]
                        key = seed, t, x, y, z
                        if key not in gold:
                            d = ask_dense(world.step(t)[x - 4 : x + 19], [x, y, z])
                            gold[key] = hashlib.blake2b(d, digest_size=16).hexdigest()
                        assert gold[key] == v[-1]
                        w.writerow(
                            [seed, phase, case, mode, *v[:11], r[12], *v[13:], *meta]
                        )
    print("V13" if versions else "V12", "dense states", len(gold), flush=True)
    (vv.summary if versions else summary)(out, out)


def summary(src, out):
    rng = np.random.default_rng(74019)
    records = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in SEEDS:
            phase = int(rng.integers(60))
            w = Tunnel(s, "moving")
            for c, m in itertools.product(CASES, MODES):
                valid = {}
                prev = changes = misses = work = streak = longest = 0
                stable = checked = recovered = old = old_x = 0
                last = -1
                cmd = (0, 0, 0)
                for t in range(95):
                    r = next(it)
                    assert [
                        r[k] for k in ("seed", "phase", "case", "mode", "tick")
                    ] == list(map(str, [s, phase, c, m, t]))
                    x, y, h, g = (int(r[k]) for k in ("x", "y", "contact", "goal"))
                    offset = (t - 1 - phase) % 60
                    pulse = 1 <= t <= 60 and (
                        (c == "burst" and offset < 6)
                        or (c == "spaced" and offset % 10 == 0)
                    )
                    tag = (1 if y >= 24 else 46) if pulse else 0
                    obs = w.step(t)[x - 4 : x + 19].copy()
                    if tag:
                        obs[:, tag, 18] ^= True
                    keys = [v.tobytes() for v in obs]
                    dirty = [j for j, v in enumerate(keys) if valid.get(x - 4 + j) != v]
                    n = len(dirty)
                    miss = bool(t and n > 4)
                    if t and m != "discard" and tag == prev:
                        assert n <= max(0, old - 4) + 3 and abs(x - old_x) <= 1
                        checked += 1
                    stable = stable + 1 if miss and tag == prev else int(miss)
                    if m != "discard":
                        assert stable <= 19
                    old, old_x, prev = n, x, tag
                    if miss:
                        last = t
                        misses += 1
                        streak += 1
                        longest = max(longest, streak)
                        dirty = sorted(dirty, reverse=m == "front")[
                            : 0 if m == "discard" else 4
                        ]
                    else:
                        recovered += int(streak > 0)
                        streak = 0
                        cmd = tuple(int(r[k]) for k in ("px", "py", "pz"))
                    assert cmd == tuple(int(r[k]) for k in ("ax", "ay", "az"))
                    changes += int(cmd != tuple(int(r[k]) for k in ("px", "py", "pz")))
                    assert (
                        int(r["late"]),
                        int(r["dirty"]),
                        int(r["built"]),
                        int(r["mask"]),
                    ) == (miss, n, len(dirty), sum(1 << j for j in dirty))
                    for j in dirty:
                        valid[x - 4 + j] = keys[j]
                    if t:
                        assert len(dirty) <= 4
                        work += len(dirty)
                    if h or g:
                        break
                records.append(
                    {
                        "seed": s,
                        "case": c,
                        "mode": m,
                        "ticks": t + 1,
                        "work": work,
                        "misses": misses,
                        "changed": changes,
                        "checked": checked,
                        "recoveries": recovered,
                        "longest": longest,
                        "end_late": int(streak > 0),
                        "contact": h,
                        "goal": g,
                        "last": last,
                    }
                )
        assert next(it, None) is None
    save(out / "episodes.csv", records)
    totals = []
    data = {}
    for c, m in itertools.product(CASES, MODES):
        a = [r for r in records if (r["case"], r["mode"]) == (c, m)]
        totals.append(
            {
                "case": c,
                "mode": m,
                **{
                    k: (max if k == "longest" else sum)(r[k] for r in a)
                    for k in list(a[0])[3:-1]
                },
            }
        )
        data[c, m] = np.array([r["contact"] for r in a])
    save(out / "summary.csv", totals)
    boot = np.random.default_rng(19249).integers(128, size=(10000, 128))
    tests = []
    for c, m in itertools.product(CASES, ["discard", "rear"]):
        v = data[c, "front"] - data[c, m]
        lo, hi = np.percentile(v[boot].mean(1), [2.5, 97.5])
        tests.append(
            {
                "case": c,
                "contrast": "front-" + m,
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
