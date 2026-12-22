"""Versioned planes under a transform count limit. All versions in a slot are exact."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume import UNIQUE, Tunnel, distance
from volume_partial import CASES, run

SEEDS = range(16000, 16128)
MODES = ("discard", "front", "front2", "rear2")
SIZE = 48 * 36 * 2


class Versions:
    def __init__(self, mode):
        self.mode = mode
        self.capacity = 2 if mode.endswith("2") else 1
        self.cache = {}
        self.log = []

    def query(self, pos, obs):
        start = int(pos[0]) - 4
        self.cache = {j: a for j, a in self.cache.items() if start <= j < start + 23}
        dirty = []
        checks = hits = 0
        for j, v in enumerate(obs, start):
            versions = self.cache.setdefault(j, [])
            for k, (old, _) in enumerate(versions):
                checks += 1
                if np.array_equal(old, v):
                    hits += k
                    versions.insert(0, versions.pop(k))
                    break
            else:
                dirty.append(j)
        miss = bool(self.log and len(dirty) > 4)
        selected = dirty
        if miss:
            selected = (
                []
                if self.mode == "discard"
                else (dirty[:4] if self.mode == "rear2" else dirty[-4:])
            )
        mask = 0
        for j in selected:
            v = obs[j - start].copy()
            versions = self.cache[j]
            if len(versions) == self.capacity:
                versions.pop()
            versions.insert(0, (v, distance(v)))
            mask |= 1 << (j - start)
        self.log.append(
            (len(dirty), mask, checks, sum(map(len, self.cache.values())), hits)
        )
        if miss:
            return None, len(selected)
        field = np.stack([self.cache[j][0][1] for j in range(start, start + 23)])
        q = UNIQUE + [4, pos[1], pos[2]]
        ok = (q[:, 1] > 0) & (q[:, 1] < 47) & (q[:, 2] > 0) & (q[:, 2] < 35)
        x, y, z = q[ok].T
        dx = np.arange(-5, 6)[:, None]
        out = np.zeros(len(q), np.uint8)
        out[ok] = (field[x + dx, y, z] + dx * dx).min(0)
        return out, len(selected)


def summary(src, out):
    records = []
    rng = np.random.default_rng(12742)
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for s in SEEDS:
            phase = int(rng.integers(60))
            world = Tunnel(s, "moving")
            for c, m in itertools.product(CASES, MODES):
                cap = 1 + int(m in ["front2", "rear2"])
                cache = {}
                work = misses = checks = peak = hits = effective = 0
                last = (0, 0, 0)
                old_x = 6
                for t in range(95):
                    r = next(it)
                    assert [
                        r[k] for k in ("seed", "phase", "case", "mode", "tick")
                    ] == list(map(str, [s, phase, c, m, t]))
                    x, y, h, g = (int(r[k]) for k in ("x", "y", "contact", "goal"))
                    assert 0 <= x - old_x <= 1
                    old_x = x
                    offset = (t - 1 - phase) % 60
                    obs = world.step(t)[x - 4 : x + 19].copy()
                    if 1 <= t <= 60 and (
                        (c == "burst" and offset < 6)
                        or (c == "spaced" and offset % 10 == 0)
                    ):
                        obs[:, 1 if y >= 24 else 46, 18] ^= True
                    keys = [v.tobytes() for v in obs]
                    slots = [cache.get(j, []) for j in range(x - 4, x + 19)]
                    dirty = [j for j, row in enumerate(slots) if keys[j] not in row]
                    reuse = sum(
                        len(row) == 2 and row[0] == keys[j]
                        for j, row in enumerate(slots)
                    )
                    n = (
                        sum(bool(row) for row in slots)
                        + reuse
                        + sum(len(slots[j]) == 2 for j in dirty)
                    )
                    late = int(t > 0 and len(dirty) > 4)
                    writes = (
                        dirty
                        if not late
                        else sorted(dirty, reverse=m != "rear2")[
                            : 0 if m == "discard" else 4
                        ]
                    )
                    cache = {}
                    for j, row in enumerate(slots):
                        if j not in dirty or j in writes:
                            row = [a for a in row if a != keys[j]] + [keys[j]]
                        cache[j + x - 4] = row[-cap:]
                    size = sum(map(len, cache.values()))
                    assert tuple(
                        int(r[k])
                        for k in (
                            "late",
                            "dirty",
                            "built",
                            "mask",
                            "comparisons",
                            "slots",
                            "reuse",
                        )
                    ) == (
                        late,
                        len(dirty),
                        len(writes),
                        sum(1 << j for j in writes),
                        n,
                        size,
                        reuse,
                    )
                    assert size <= cap * 23 and (not t or len(writes) <= 4)
                    peak = max(peak, size)
                    checks += n
                    hits += reuse
                    misses += late
                    if t:
                        work += len(writes)
                    proposed = tuple(int(r[k]) for k in ("px", "py", "pz"))
                    if not late:
                        last = proposed
                    assert last == tuple(int(r[k]) for k in ("ax", "ay", "az"))
                    effective += int(last != proposed)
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
                        "changed": effective,
                        "checks": checks,
                        "reuse": hits,
                        "peak": peak * SIZE,
                        "capacity": cap * 23 * SIZE,
                        "contact": h,
                        "goal": g,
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
                    k: (max if k in ("peak", "capacity") else sum)(r[k] for r in a)
                    for k in list(a[0])[3:]
                },
            }
        )
        data[c, m] = np.array([r["contact"] for r in a])
    save(out / "summary.csv", totals)
    boot = np.random.default_rng(9271).integers(128, size=(10000, 128))
    tests = []
    for c, m in itertools.product(CASES, ["discard", "front", "rear2"]):
        v = data[c, "front2"] - data[c, m]
        lo, hi = np.percentile(v[boot].mean(1), [2.5, 97.5])
        tests.append(
            {
                "case": c,
                "contrast": "front2-" + m,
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
    run(Path(sys.argv[1]), versions=True)
