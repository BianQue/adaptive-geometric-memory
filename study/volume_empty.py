"""V15: shared empty field and independently reconstructed version histories."""

import csv
import gzip
import itertools
import sys
from pathlib import Path

import numpy as np

from planner_run import save
from volume import UNIQUE, Tunnel, distance
from volume_camera import Camera, ordered
from volume_dynamics import run_episode, scene
from volume_versions import Versions

SEEDS = range(20000, 20064)
MODES = ("unlimited", "front", "front2", "shared", "shared2")
EMPTY = np.full((48, 36), 36, np.uint8)
EMPTY.flags.writeable = False


class Shared:
    def __init__(self, mode):
        self.depth = 2 if mode.endswith("2") else 1
        self.slots = {}
        self.log = []

    def query(self, pos, obs):
        base = int(pos[0]) - 4
        self.slots = {j: v for j, v in self.slots.items() if base <= j < base + 23}
        current = [EMPTY] * 23
        dirty = []
        checks = reuse = 0
        for k in np.flatnonzero(obs.any(axis=(1, 2))).tolist():
            slot = self.slots.setdefault(base + k, [])
            for idx, (a, d) in enumerate(slot):
                checks += 1
                if np.array_equal(a, obs[k]):
                    current[k] = d
                    reuse += int(idx > 0)
                    slot.insert(0, slot.pop(idx))
                    break
            else:
                dirty.append(k)
        late = bool(self.log and len(dirty) > 4)
        selected = dirty[-4:] if late else dirty
        for k in selected:
            slot = self.slots[base + k]
            v = obs[k].copy()
            assert v.any()
            current[k] = distance(v)
            slot.insert(0, (v, current[k]))
            del slot[self.depth :]
        self.log.append(
            (
                len(dirty),
                sum(1 << k for k in selected),
                checks,
                sum(map(len, self.slots.values())),
                reuse,
            )
        )
        if late:
            return None, len(selected)
        q = UNIQUE + [4, pos[1], pos[2]]
        ok = (q[:, 1] > 0) & (q[:, 1] < 47) & (q[:, 2] > 0) & (q[:, 2] < 35)
        x, y, z = q[ok].T
        dx = np.arange(-5, 6)[:, None]
        out = np.zeros(len(q), np.uint8)
        out[ok] = (np.stack(current)[x + dx, y, z] + dx * dx).min(0)
        return out, len(selected)


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    model = scene()
    with gzip.open(out / "trace.csv.gz", "wt", newline="", compresslevel=3) as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "n",
                "seed",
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
                "checks",
                "slots",
                "reuse",
            ]
        )
        for n, s, m in itertools.product((17, 33), SEEDS, MODES):
            policy = None
            if m != "unlimited":
                policy = Shared(m) if m.startswith("shared") else Versions(m)
            a = run_episode(
                model,
                s,
                "rebuild",
                0,
                "coast",
                intervention=Camera(n),
                timed_edits=True,
                scheduler=policy,
            )
            b = run_episode(
                model,
                s,
                "rebuild",
                0,
                "coast",
                forced=[r[10] for r in a],
                intervention=Camera(n),
                timed_edits=True,
            )
            for r, v in zip(a, b, strict=True):
                assert r[:4] == v[:4] and r[7:11] == v[7:11] and r[13:21] == v[13:21]
                if not r[10]:
                    assert r[4:7] == v[4:7] and r[-1] == v[-1]
                else:
                    assert r[-1] is None
                meta = policy.log[r[0]] if policy else [23, (1 << 23) - 1, 0, 0, 0]
                w.writerow([n, s, m, *v[:11], r[12], *v[13:], *meta])
    summary(out, out)


def reconstruct(old, x, view, mode, initial):
    # Oldest first; the live scheduler stores newest first.
    cap = 1 + int(mode.endswith("2"))
    shared = mode.startswith("shared")
    active = [old.get(j, []) for j in range(x - 4, x + 19)]
    keys = [v.tobytes() for v in view]
    nonempty = set(np.flatnonzero(view.any(axis=(1, 2))).tolist())
    required = nonempty if shared else set(range(23))
    dirty = sorted(i for i in required if keys[i] not in active[i])
    reuse = {i for i in required if len(active[i]) == 2 and keys[i] == active[i][0]}
    checks = (
        sum(bool(active[i]) for i in required)
        + len(reuse)
        + sum(len(active[i]) == 2 for i in dirty)
    )
    late = int(not initial and len(dirty) > 4)
    written = dirty[-4:] if late else dirty
    after = {}
    for i, slot in enumerate(active):
        if i in required and (i not in dirty or i in written):
            slot = [j for j in slot if j != keys[i]] + [keys[i]]
        after[x - 4 + i] = slot[-cap:]
    meta = (
        late,
        len(written),
        len(dirty),
        sum(1 << j for j in written),
        checks,
        sum(map(len, after.values())),
        len(reuse),
    )
    return after, meta, len(nonempty.intersection(written)), len(reuse - nonempty)


def classify(out):
    totals = []
    path = Path("volume_results/camera")
    with gzip.open(path / "trace.csv.gz", "rt") as f:
        src = [
            r for r in csv.DictReader(f) if r["n"] == "33" and r["mode"] == "unlimited"
        ]
    with (path / "matched.csv").open() as f:
        targets = {
            (int(r["n"]), int(r["seed"])): int(r["hits"])
            for r in csv.DictReader(f)
            if r["mode"] == "front2"
        }
    for n in (17, 33):
        total = empty = 0
        for s, group in itertools.groupby(src, key=lambda r: int(r["seed"])):
            world = Tunnel(s, "moving")
            old = {}
            per = 0
            for t, r in enumerate(group):
                x, y, z = (int(r[k]) for k in ("x", "y", "z"))
                v = ordered((x, y, z), world.step(t)[x - 4 : x + 19], n)
                old, meta, _, e = reconstruct(old, x, v, "front2", not t)
                empty += e
                per += meta[-1]
            assert per == targets.pop((n, s))
            total += per
        totals.append(
            {"n": n, "reuse": total, "empty": empty, "nonempty": total - empty}
        )
    assert not targets
    save(out / "v14_hits.csv", totals)
    print(totals, flush=True)


def summary(src, out):
    records = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for n, s, m in itertools.product((17, 33), SEEDS, MODES):
            w = Tunnel(s, "moving")
            mem = {}
            charged = work = hits = empty = misses = 0
            cmd = (0, 0, 0)
            for t in range(95):
                r = next(it)
                assert [r[k] for k in ("n", "seed", "mode", "tick")] == list(
                    map(str, [n, s, m, t])
                )
                x, y, z, h, g = (int(r[k]) for k in ("x", "y", "z", "contact", "goal"))
                view = ordered((x, y, z), w.step(t)[x - 4 : x + 19], n)
                if m == "unlimited":
                    meta = (0, 23, 23, (1 << 23) - 1, 0, 0, 0)
                    actual = 23
                    e = 0
                else:
                    mem, meta, actual, e = reconstruct(mem, x, view, m, not t)
                    assert not t or meta[1] <= 4
                assert meta == tuple(
                    int(r[k])
                    for k in (
                        "late",
                        "built",
                        "dirty",
                        "mask",
                        "checks",
                        "slots",
                        "reuse",
                    )
                )
                if t:
                    work += actual
                    charged += meta[1]
                if not meta[0]:
                    cmd = tuple(int(r[k]) for k in ("px", "py", "pz"))
                assert cmd == tuple(int(r[k]) for k in ("ax", "ay", "az"))
                misses += meta[0]
                hits += meta[-1]
                empty += e
                if h or g:
                    break
            records.append(
                {
                    "n": n,
                    "seed": s,
                    "mode": m,
                    "ticks": t + 1,
                    "units": charged,
                    "transforms": work,
                    "delivered": t + 1 - misses,
                    "misses": misses,
                    "old_empty": empty,
                    "old_nonempty": hits - empty,
                    "contact": h,
                    "goal": g,
                }
            )
        assert next(it, None) is None
    save(out / "episodes.csv", records)
    totals = []
    tests = []
    boot = np.random.default_rng(39051).integers(len(SEEDS), size=(10000, len(SEEDS)))
    for n in [17, 33]:
        contacts = {}
        for m in MODES:
            a = [r for r in records if (r["n"], r["mode"]) == (n, m)]
            totals.append(
                {"n": n, "mode": m, **{k: sum(r[k] for r in a) for k in list(a[0])[3:]}}
            )
            contacts[m] = np.array([r["contact"] for r in a])
        for m, b in [
            ("shared2", "shared"),
            ("front2", "front"),
            ("shared", "front"),
            ("shared2", "front2"),
        ]:
            d = contacts[m] - contacts[b]
            lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
            tests.append(
                {
                    "n": n,
                    "contrast": m + "-" + b,
                    "mean": d.mean(),
                    "lo": lo,
                    "hi": hi,
                    "positive": int((d > 0).sum()),
                    "negative": int((d < 0).sum()),
                }
            )
    save(out / "summary.csv", totals)
    save(out / "tests.csv", tests)
    print(
        (out / "summary.csv").read_text(), (out / "tests.csv").read_text(), flush=True
    )
    classify(out)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    run(Path(sys.argv[1]))
