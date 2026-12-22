import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

from volume import DIR, FINISH, INV, LEN, SLOPE, START, UNIQUE, Tunnel
from volume_stats import analyze


def oracle(mask, pos):
    x, _y, _z = map(int, pos)
    lo = x - 4
    d = distance_transform_edt(~mask[lo : x + 19])
    q = UNIQUE + pos
    ok = (q[:, 1] >= 1) & (q[:, 1] < 47) & (q[:, 2] >= 1) & (q[:, 2] < 35)
    v = q[ok].copy()
    v[:, 0] -= lo
    a = np.zeros(LEN, np.uint8)
    a[ok] = np.minimum(36, np.rint(d[tuple(v.T)] ** 2)).astype("u1")
    b = a[INV]
    lens = np.where((b < 4).any(1), (b < 4).argmax(1), 13)
    rank = (
        lens * 5000
        + np.where(np.arange(13) < lens[:, None], np.minimum(25, b), 0).sum(1)
        - (SLOPE**2).sum(1)
    )
    best = rank.argmax()
    move = DIR[best] if lens[best] else np.zeros(3, int)
    return hashlib.blake2b(a, digest_size=16).hexdigest(), tuple(move)


def hit(mask, a, b):
    lo = np.minimum(a, b) - 2
    hi = np.maximum(a, b) + 3
    lo = np.maximum(lo, 0)
    p = np.argwhere(mask[tuple(slice(i, j) for i, j in zip(lo, hi))]) + lo
    v = b - a
    d = p - a
    u = p - b
    length = v @ v
    near = ((d * d).sum(1) <= 2) | ((u * u).sum(1) <= 2)
    along = d @ v
    mid = (along > 0) & (along < length)
    return int(
        np.any(near | (mid & (4 * ((d * d).sum(1) * length - along**2) <= 9 * length)))
    )


def verify(root, out):
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    analyze(root, out)
    cache = {}
    count = 0
    with (
        (root / "episodes.csv").open() as f,
        gzip.open(root / "steps.csv.gz", "rt") as g,
    ):
        episodes = list(csv.reader(f))[1:]
        it = csv.reader(g)
        next(it)
        for i, r in enumerate(episodes):
            fam, seed, _rep, us, mode = r[:5]
            n, goal, contact, misses, builds, init, geom, elapsed, sense = map(
                int, r[5:]
            )
            assert 0 < n <= 88
            w = Tunnel(int(seed), fam)
            pos = START.copy()
            tot = np.zeros(6, np.int64)
            prev = {}
            for t in range(n):
                a = next(it)
                assert a[:5] == r[:5] and int(a[5]) == t
                assert tuple(pos) == tuple(map(int, a[6:9]))
                nxt = np.array(a[9:12], int)
                s = a[12]
                start, reb, geo, time, obs, late, c, *move = map(int, a[13:])
                assert (start > 0) == (t == 0) and time >= geo > 0 and obs > 0
                assert late == int(int(us) > 0 and time > int(us) * 1000)
                key = (fam, seed, t, *pos)
                mask = w.step(t)
                if key not in cache:
                    cache[key] = oracle(mask, pos)
                assert cache[key] == (s, tuple(move)), (r[:5], t)
                assert np.array_equal(nxt, pos if late else pos + move)
                assert hit(mask, pos, nxt) == c
                if mode in ("direct", "cache"):
                    x = pos[0]
                    part = {j: mask[j].tobytes() for j in range(x - 4, x + 19)}
                    assert sum(prev.get(j) != b for j, b in part.items()) == reb
                    prev = part
                elif mode == "rebuild":
                    assert reb == 23
                tot += [late, reb, start, geo, time, obs]
                pos = nxt
                count += 1
                finished = bool(c or pos[0] >= FINISH or t == 87)
                assert finished == (t == n - 1)
            assert c == contact and goal == int(pos[0] >= FINISH and not c)
            assert list(tot) == [misses, builds, init, geom, elapsed, sense]
            if (i + 1) % 1000 == 0:
                print("verified", i + 1, count, len(cache), flush=True)
        assert next(it, None) is None
    proof = {
        "episodes": len(episodes),
        "ticks": count,
        "distinct_states": len(cache),
        "ordered_values": count * LEN,
        "hashes": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                root / "episodes.csv",
                root / "steps.csv.gz",
                out / "summary.csv",
                out / "tests.csv",
            ]
        },
    }
    (out / "verified.json").write_text(json.dumps(proof, indent=2) + "\n")
    print(proof)


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
