"""Post-lock checks from public depth inputs, tick records and matched endpoints."""

import csv
import gzip
import hashlib
import itertools
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from depth_stream import TUM, WASHINGTON, read_movie

ROOT = Path("volume_results")


def load(key, stem="ticks"):
    with (ROOT / key / (stem + ".csv")).open() as f:
        return list(csv.DictReader(f))


def verify_values(r, **expected):
    for k, v in expected.items():
        if isinstance(v, (float, np.floating)):
            assert abs(float(r[k]) - v) < 1e-9, (k, r[k], v)
        else:
            assert r[k] == str(v), (k, r[k], v)


def motion():
    key = "motion_learn"
    episodes = load(key, "episodes")
    modes = ["hold", "velocity", "ar", "cumulative", "auto", "future"]
    labels = list(itertools.product(range(42000, 42048), ["novel", "reversed"], modes))
    assert len(episodes) == len(labels)
    data = defaultdict(list)
    with gzip.open(ROOT / key / "trace.csv.gz", "rt") as f:
        it = csv.DictReader(f)
        for row, (s, c, m) in zip(episodes, labels, strict=True):
            verify_values(row, seed=s, case=c, mode=m)
            n = int(row["ticks"])
            assert 1 <= n <= 100
            step = None
            for t in range(n):
                r = next(it)
                verify_values(r, seed=s, case=c, mode=m, tick=t)
                if t:
                    assert int(r["pos"]) == step
                pos, step = int(r["pos"]), int(r["step"])
                assert (
                    sum(
                        abs(a - b)
                        for a, b in zip(
                            np.unravel_index(pos, (12, 20, 28)),
                            np.unravel_index(step, (12, 20, 28)),
                            strict=True,
                        )
                    )
                    <= 1
                )
                assert (r["prediction"] == "-") == (r["pre"] == "1")
                assert int(r["hit"]) + int(r["placed"]) <= 1
                if t < n - 1:
                    assert r["hit"] == r["placed"] == "0"
            verify_values(
                row,
                **{k: r[k] for k in ["pre", "hit", "placed", "fitted"]},
                timeout=int(r["hit"] == r["placed"] == "0"),
            )
            assert n == 100 or row["timeout"] == "0"
            data[c, m].append(row)
        assert next(it, None) is None
    sums = load(key, "summary")
    tests = load(key, "tests")
    assert len({(r["case"], r["mode"]) for r in sums}) == len(sums) == 12
    assert len({(r["case"], r["vs"], r["endpoint"]) for r in tests}) == len(tests) == 30
    for r in sums:
        g = data[r["case"], r["mode"]]
        assert len(g) == 48
        verify_values(r, **{k: sum(int(q[k]) for q in g) for k in list(r)[2:]})
    weights = np.random.default_rng(271828).integers(48, size=(10000, 48))
    for r in tests:
        c, k = r["case"], r["endpoint"]
        d = np.subtract(*[[int(a[k]) for a in data[c, m]] for m in ["ar", r["vs"]]])
        lo, hi = np.quantile(d[weights].sum(1) / 48, [0.025, 0.975])
        verify_values(
            r,
            lo=lo,
            hi=hi,
            mean=d.sum() / 48,
            positive=np.sum(d > 0),
            negative=np.sum(d < 0),
        )
    print(
        "V27:",
        len(episodes),
        "episodes, 30 contrasts,",
        sum(int(r["ticks"]) for r in episodes),
        "ticks",
    )


def ids(text):
    a = np.fromstring(text, dtype=int, sep=" ")
    assert len(a) == len(set(a)) == 24 and min(a) >= 0 and max(a) < 192
    return a


def sample(frames, group, stat, j):
    start = int(stat.get("start", 0))
    n = 159 if j < 4 else 95
    assert len(group) == n
    blocks = (
        frames[start : start + n + 1]
        .reshape(n + 1, 12, 40, 16, 40)
        .swapaxes(2, 3)
        .reshape(n + 1, 192, 1600)
    )
    last = np.full(192, start)
    rng = np.random.default_rng(28000 + j)
    cost = flips = valid = probe = age = 0
    for t, r in enumerate(group, 1):
        choose = ids(r["selected"])
        if stat["mode"] in ("guard", "lottery"):
            assert np.array_equal(choose[:12], np.argsort(last, kind="stable")[:12])
        if stat["mode"] in ("cycle", "cyclic", "age"):
            assert np.array_equal(choose, 24 * ((t - 1) % 8) + np.arange(24))
        last[choose] = start + t
        old = blocks[last - start, np.arange(192)]
        new = blocks[t]
        missing = np.logical_xor(old, new)
        both = np.logical_and(old, new)
        err = np.minimum(500, np.abs(np.subtract(old, new, dtype=np.int32)))
        err[missing] = 500
        verify_values(r, t=t, flips=missing.sum(), valid=both.sum(), cost=err.sum())
        cost += err.sum()
        flips += missing.sum()
        valid += both.sum()
        if "audit" in r:
            draw = ids(r["audit"])
            assert np.array_equal(draw, rng.choice(192, 24, replace=False))
            value = err[draw].sum()
            verify_values(r, probe=value)
            probe += value
        else:
            current = start + t - last.min()
            verify_values(r, age=current)
            age = max(age, current)
    verify_values(
        stat,
        loss=cost / (n * 307200 * 500),
        flips=flips / (n * 307200),
        valid_mm=(cost - 500 * flips) / valid,
    )
    if "probe" in stat:
        verify_values(
            stat, probe=probe / (n * 38400 * 500), frames=n + 1, blocks=192 + n * 24
        )
    else:
        verify_values(stat, never=np.sum(last == start), age=age)


def field(frame):
    # Min-plus reduction over integer offsets; different from EDT and KD tree.
    v = np.where(frame[144:336, 224:416] <= 2000, 0, 256).astype(np.uint16)
    a = np.full_like(v, 256)
    for dx in range(-15, 16):
        a[:, 16:176] = np.minimum(a[:, 16:176], v[:, 16 + dx : 176 + dx] + dx**2)
    return np.minimum.reduce(
        [a[16 + dy : 176 + dy, 16:176] + dy**2 for dy in range(-15, 16)]
    )


def cursor(p, t, late):
    y, x = divmod(p, 160)
    v, u = divmod(t, 160)
    return p if late else 160 * (y + np.sign(v - y)) + x + np.sign(u - x)


def planar(z, time, groups, paired):
    start = 160 if paired else 0
    prev = field(z[start])
    h = np.s_[144:336, 224:416]
    state = defaultdict(lambda: 12880)
    pos = 12880
    for t in range(start + 1, start + 159):
        a = field(z[t])
        dig = hashlib.sha256(a.tobytes()).hexdigest()
        target = int(a.argmax())
        budget = 1000 * (time[t + 1] - time[t])
        delta = np.logical_xor(z[t] <= 2000, z[t - 1] <= 2000)
        outside = delta.copy()
        outside[h] = False
        remote = int(outside.any() and (paired or not delta[h].any()))
        tilework = (
            sum(
                delta[y : y + 72, x : x + 72].any()
                for y in range(144, 304, 40)
                for x in range(224, 384, 40)
            )
            * 5184
        )
        for rep in range(3 if paired else 5):
            group = groups[t, rep]
            size = 8 if paired else 4
            assert sorted(int(r["order"]) for r in group) == list(range(size))
            assert len({(r["mode"], r.get("changed")) for r in group}) == size
            for r in group:
                m = r["mode"]
                c = int(r.get("changed", 0))
                k = (m, c, rep)
                work = {
                    "whole": 307200 * (c * remote if paired else delta.any()),
                    "crop": 0 if paired else 36864 * delta[h].any(),
                    "tiles": 0 if paired else tilework,
                    "rebuild": 307200,
                }[m]
                verify_values(r, digest=dig, target=target, work=work, remote=remote)
                late = int(r["ns"]) > budget
                q = cursor(state[k], target, late)
                if paired:
                    verify_values(
                        r, budget=budget, p=pos, q=cursor(pos, target, late), shadow=q
                    )
                else:
                    verify_values(
                        r,
                        budget_ns=budget,
                        late=int(late),
                        before=state[k],
                        after=q,
                        stable=int(np.array_equal(prev, a)),
                    )
                state[k] = q
        prev = a
        pos = cursor(pos, target, False)


def voxel(z, time, groups):
    shape = (80, 60, 64)

    def project(frame):
        y, x = np.where((frame > 0) & (frame < 3200))
        d = frame[y, x].astype(int)
        ijk = np.column_stack(
            [((x - 319.5) * d // 26250) + 40, ((y - 239.5) * d // 26250) + 30, d // 50]
        ).astype(int)
        good = ijk[((ijk >= 0) & (ijk < shape)).all(1)]
        out = np.zeros(shape, bool)
        out[tuple(good.T)] = True
        return out

    prev = project(z[320])
    ps = defaultdict(lambda: (40, 30, 12))
    offsets = np.array(
        [
            v
            for v in itertools.product(range(-2, 3), repeat=3)
            if sum(i * i for i in v) <= 4
        ]
    )
    for t in range(321, 639):
        a = project(z[t])
        delta = a != prev
        waypoint = (60, 40, 44) if (t - 321) % 160 < 80 else (20, 20, 44)
        budget = 1000 * (time[t + 1] - time[t])
        for rep in range(3):
            group = groups[t, rep]
            assert len(group) == 4
            ref = ps[rep, "incremental"]
            ps[rep, "paired"] = ref
            loc = int(delta[tuple(slice(max(i - 3, 0), i + 4) for i in ref)].sum())
            rem = delta.sum() - loc
            for r in group:
                m = r["mode"]
                p = ps[rep, m]
                pts = np.array(
                    list(
                        itertools.product(
                            *(
                                range(max(0, x - 1), min(n, x + 2))
                                for x, n in zip(p, shape, strict=True)
                            )
                        )
                    )
                )
                near = pts[:, None] + offsets
                ok = ((near >= 0) & (near < shape)).all(2)
                occ = (
                    a[tuple(np.clip(near, 0, np.subtract(shape, 1)).transpose(2, 0, 1))]
                    & ok
                ).any(1)
                candidates = pts[~occ]
                q = tuple(
                    min(candidates, key=lambda x: sum((x - waypoint) ** 2), default=p)
                )
                after = p if int(r["ns"]) > budget else q
                idx = np.flatnonzero((pts == after).all(1)).item()
                verify_values(
                    r,
                    pre=np.ravel_multi_index(p, shape),
                    proposal=np.ravel_multi_index(q, shape),
                    after=np.ravel_multi_index(after, shape),
                    budget=budget,
                    local=loc,
                    remote=rem,
                    edits={"incremental": loc + rem, "paired": loc}.get(m, -1),
                    blocked=int(occ[idx]),
                    bits=int.from_bytes(np.packbits(occ).tobytes(), "big"),
                    error=sum(np.subtract(after, waypoint) ** 2),
                )
                ps[rep, m] = after
        prev = a


def timing():
    from control_pairs import summary as pairs
    from service_replay import summary as natural
    from voxel_service import summarize

    with tempfile.TemporaryDirectory() as tmp:
        for name, fn in [
            ("service", natural),
            ("control_pairs", pairs),
            ("voxel_service", summarize),
        ]:
            fn(ROOT / name, Path(tmp))
            assert (Path(tmp) / "summary.csv").read_bytes() == (
                ROOT / name / "summary.csv"
            ).read_bytes()


def main():
    motion()
    timing()
    specs = {
        "motion_blocks": (0, 160, 10),
        "coverage_check": (0, 320, 8),
        "service": (0, 160, 0),
        "control_pairs": (160, 320, 0),
        "voxel_service": (320, 640, 0),
    }
    rows = {k: load(k) for k in specs}
    meta = {k: load(k, "inputs") for k in specs}
    assert [len(rows[k]) for k in specs] == [13960, 5088, 12640, 15168, 15264]
    seen = set()
    for j, name in enumerate((*TUM, *WASHINGTON)):
        frames, time, manifest = read_movie(name, 640)
        assert len(manifest) == (640 if j < 4 else 96)
        for r in manifest:
            assert r["sha256"] not in seen
            seen.add(r["sha256"])
        for key, (lo, hi, count) in specs.items():
            if j >= 4 and key != "motion_blocks":
                continue
            assert [r for r in meta[key] if r["scene"] == name] == [
                {k: str(v) for k, v in r.items()} for r in manifest[lo:hi]
            ]
            data = [r for r in rows[key] if r["scene"] == name]
            if count:
                stats = [s for s in load(key, "summary") if s["scene"] == name]
                assert (
                    len(stats)
                    == len({(s["mode"], s.get("start")) for s in stats})
                    == count
                )
                for stat in stats:
                    g = [
                        r
                        for r in data
                        if r["mode"] == stat["mode"]
                        and r.get("start") == stat.get("start")
                    ]
                    sample(frames, g, stat, j)
            else:
                groups = defaultdict(list)
                for r in data:
                    groups[int(r.get("t", r.get("tick"))), int(r["rep"])].append(r)
                if key == "voxel_service":
                    voxel(frames, time, groups)
                else:
                    planar(frames, time, groups, key == "control_pairs")
        print("Verified", name, flush=True)
    assert len(seen) == 3328
    print("All raw checks passed", len(seen), "distinct frames")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
