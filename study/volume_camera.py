"""First-hit feedback with discrete rays and bounded plane service (V14)."""

import csv
import gzip
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

from planner_run import save
from volume import Tunnel
from volume_dynamics import run_episode, scene
from volume_versions import Versions

SEEDS = range(18000, 18064)
MODES = ("unlimited", "discard", "front", "front2")


@lru_cache
def rays(n):
    u = np.linspace(-1, 1, n)
    a, b = np.meshgrid(u, u)
    step = np.arange(1, 19)[:, None]
    return (
        step + 4,
        np.rint(step * a.ravel()).astype(int),
        np.rint(step * b.ravel()).astype(int),
    )


def first(pos, obs, n):
    x, y, z = rays(n)
    y = y + pos[1]
    z = z + pos[2]
    inside = (y >= 0) & (y < 48) & (z >= 0) & (z < 36)
    hit = inside & obs[x, y.clip(0, 47), z.clip(0, 35)]
    cols = np.flatnonzero(hit.any(axis=0))
    i = hit.argmax(axis=0)[cols]
    v = np.zeros_like(obs)
    v[i + 5, y[i, cols], z[i, cols]] = True
    return v


class Camera:
    def __init__(self, n):
        self.n = n

    def observe(self, t, pos, obs):
        obs[:] = first(pos, obs, self.n)


def ordered(pos, obs, n):
    # Integer slopes, progressive ray termination, including occlusion by boundary cells.
    k = n // 2
    u, v = np.mgrid[-k : k + 1, -k : k + 1].reshape(2, -1)
    result = np.zeros_like(obs)
    for d in range(1, 19):
        y = np.rint(u * d / k).astype(int) + pos[1]
        z = np.rint(v * d / k).astype(int) + pos[2]
        live = (y >= 0) & (y < 48) & (z >= 0) & (z < 36)
        y, z, u, v = y[live], z[live], u[live], v[live]
        stop = obs[d + 4, y, z]
        result[d + 4, y[stop], z[stop]] = True
        u, v = u[~stop], v[~stop]
    return result


def run(out):
    out.mkdir(exist_ok=False, parents=True)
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
        for n in (17, 33):
            for s in SEEDS:
                for m in MODES:
                    policy = None if m == "unlimited" else Versions(m)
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
                        assert (
                            r[:4] == v[:4]
                            and r[7:11] == v[7:11]
                            and r[13:21] == v[13:21]
                        )
                        if not r[10]:
                            assert r[4:7] == v[4:7] and r[-1] == v[-1]
                        info = (
                            policy.log[r[0]]
                            if policy is not None
                            else [23, (1 << 23) - 1, 0, 0, 0]
                        )
                        w.writerow([n, s, m, *v[:11], r[12], *v[13:], *info])
            print("completed", n, flush=True)
    summary(out, out)


def matched(src, out):
    # Post hoc paired inputs: force both sensors to visit the unrestricted 33-ray path.
    import itertools

    reference = []
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        states = (
            r for r in csv.DictReader(f) if r["n"] == "33" and r["mode"] == "unlimited"
        )
        for seed, group in itertools.groupby(states, key=lambda r: int(r["seed"])):
            world = Tunnel(seed, "moving")
            policies = {
                (n, m): Versions(m) for n in (17, 33) for m in ("front", "front2")
            }
            for t, r in enumerate(group):
                assert int(r["tick"]) == t
                pos = np.array([int(r[k]) for k in ("x", "y", "z")])
                x = pos[0]
                crop = world.step(t)[x - 4 : x + 19]
                for n in (17, 33):
                    obs = first(pos, crop, n)
                    assert np.array_equal(obs, ordered(pos, crop, n))
                    for m in ("front", "front2"):
                        policy = policies[n, m]
                        policy.query(pos, obs)
            for (n, m), policy in policies.items():
                entries = policy.log[1:]
                reference.append(
                    {
                        "seed": seed,
                        "n": n,
                        "mode": m,
                        "boundaries": len(entries),
                        "hits": sum(v[4] for v in entries),
                        "misses": sum(v[0] > 4 for v in entries),
                        "checks": sum(v[2] for v in entries),
                    }
                )
    assert len(reference) == 256 and {r["seed"] for r in reference} == set(SEEDS)
    save(out / "matched.csv", reference)
    aggregate = []
    for n in (17, 33):
        for m in ("front", "front2"):
            g = [r for r in reference if r["n"] == n and r["mode"] == m]
            aggregate.append(
                {
                    "n": n,
                    "mode": m,
                    **{
                        k: sum(r[k] for r in g)
                        for k in ("boundaries", "hits", "misses", "checks")
                    },
                }
            )
    save(out / "matched_totals.csv", aggregate)
    print((out / "matched_totals.csv").read_text(), flush=True)


def summary(src, out):
    matched(src, out)
    rows = []
    seen = {}
    with gzip.open(src / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for n in (17, 33):
            for s in SEEDS:
                world = Tunnel(s, "moving")
                for mode in MODES:
                    mem = {}
                    cost = misses = effective = hits = checks = 0
                    last = (0, 0, 0)
                    for t in range(95):
                        r = next(it)
                        assert [r[k] for k in ("n", "seed", "mode", "tick")] == list(
                            map(str, [n, s, mode, t])
                        )
                        x, y, z, h, g = (
                            int(r[k]) for k in ("x", "y", "z", "contact", "goal")
                        )
                        key = n, s, t, x, y, z
                        obs = world.step(t)[x - 4 : x + 19]
                        pos = (x, y, z)
                        a = first(pos, obs, n)
                        if key not in seen:
                            assert np.array_equal(a, ordered(pos, obs, n))
                            seen[key] = r["digest"]
                        assert seen[key] == r["digest"]
                        late = 0
                        built = 23
                        if mode != "unlimited":
                            before = [mem.get(i, []) for i in range(x - 4, x + 19)]
                            v = [j.tobytes() for j in a]
                            dirty = [i for i, p in enumerate(before) if v[i] not in p]
                            late = int(t > 0 and len(dirty) > 4)
                            write = (
                                dirty
                                if not late
                                else ([] if mode == "discard" else dirty[-4:])
                            )
                            built = len(write)
                            depth = 2 if mode == "front2" else 1
                            reused = sum(
                                len(p) == 2 and p[0] == v[i]
                                for i, p in enumerate(before)
                            )
                            comparisons = (
                                sum(bool(p) for p in before)
                                + reused
                                + sum(len(before[i]) == 2 for i in dirty)
                            )
                            mem = {}
                            for i, p in enumerate(before):
                                if i in write or i not in dirty:
                                    p = [b for b in p if b != v[i]] + [v[i]]
                                mem[x - 4 + i] = p[-depth:]
                            assert tuple(
                                int(r[k])
                                for k in ("dirty", "mask", "checks", "slots", "reuse")
                            ) == (
                                len(dirty),
                                sum(1 << j for j in write),
                                comparisons,
                                sum(map(len, mem.values())),
                                reused,
                            )
                            hits += reused
                            checks += comparisons
                        assert (int(r["late"]), int(r["built"])) == (late, built)
                        if t:
                            cost += built
                        misses += late
                        proposal = tuple(int(r[k]) for k in ("px", "py", "pz"))
                        if not late:
                            last = proposal
                        assert last == tuple(int(r[k]) for k in ("ax", "ay", "az"))
                        effective += int(last != proposal)
                        if h or g:
                            break
                    rows.append(
                        {
                            "n": n,
                            "seed": s,
                            "mode": mode,
                            "ticks": t + 1,
                            "cost": cost,
                            "misses": misses,
                            "effective": effective,
                            "hits": hits,
                            "checks": checks,
                            "contact": h,
                            "goal": g,
                        }
                    )
        assert next(it, None) is None
    save(out / "episodes.csv", rows)
    totals = []
    tests = []
    boot = np.random.default_rng(93247).integers(64, size=(10000, 64))
    for n in (17, 33):
        a = {}
        for mode in MODES:
            group = [r for r in rows if r["n"] == n and r["mode"] == mode]
            totals.append(
                {
                    "n": n,
                    "mode": mode,
                    **{k: sum(r[k] for r in group) for k in list(group[0])[3:]},
                }
            )
            a[mode] = np.array([r["contact"] for r in group])
        d = a["front2"] - a["front"]
        lo, hi = np.percentile(d[boot].mean(1), [2.5, 97.5])
        tests.append(
            {
                "n": n,
                "contrast": "front2-front",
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
        "distinct views",
        len(seen),
        (out / "summary.csv").read_text(),
        (out / "tests.csv").read_text(),
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
