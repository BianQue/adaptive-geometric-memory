import ctypes as ct
import hashlib
import os
import time
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt as edt
from scipy.spatial import cKDTree

LIB = Path("rerun") / ("field.dll" if os.name == "nt" else "field.so")
KERNEL = ct.CDLL(str(LIB.resolve())).field
KERNEL.argtypes = [ct.c_uint32] + [ct.c_void_p] * 6 + [ct.c_size_t, ct.c_void_p]
KERNEL.restype = ct.c_uint32
NATIVE = ("rebuild", "cache", "direct")
BACKENDS = (*NATIVE, "roi", "repair")
X, Y, Z = 88, 48, 36
R, H = 6, 13
START = np.array([6, 24, 18])
FINISH = 69
GRID = np.indices((Y, Z))
IDX = np.arange(1, H + 1)
SLOPE = np.mgrid[-5:6, -5:6].reshape(2, -1).T
PITCH = np.rint(SLOPE[:, None, :] * IDX[None, :, None] / 5).astype(int)
OFF = np.concatenate(
    [np.broadcast_to(IDX[None, :, None], (*PITCH.shape[:2], 1)), PITCH], axis=2
)
UNIQUE, INV = np.unique(OFF.reshape(-1, 3), axis=0, return_inverse=True)
INV = INV.reshape(OFF.shape[:2])
DIR = OFF[:, 0]
LEN = len(UNIQUE)


QY = UNIQUE[:, 1]
QZ = UNIQUE[:, 2]
METHODS = [*NATIVE, "slab", "dense", "tree"]


def distance(a):
    if not a.any():
        return np.full(a.shape, R * R, np.uint8)
    return np.rint(np.minimum(edt(~a), R) ** 2).astype(np.uint8)


class Geometry:
    def __init__(self, mode):
        if mode not in METHODS and mode not in BACKENDS:
            raise ValueError(mode)
        self.mode = mode
        self.occ = np.zeros((X, Y, Z), bool)
        self.store = (
            np.full((X, Y, Z), R * R, np.uint8)
            if mode in ("slab", "rebuild", "cache", "roi", "repair")
            else None
        )
        self.valid = np.zeros(X, bool)
        self.bits = np.zeros((X, Y), np.uint64) if mode == "direct" else None
        if mode in BACKENDS:
            assert (R, H, Y, Z) == (6, 13, 48, 36)
            self.base = UNIQUE.astype(np.int32)
            self.base[:, 0] += R - 2
            self.points = self.base.copy()
            self.output = np.empty(LEN, np.uint8)
            self.ptrs = [
                a.ctypes.data if a is not None else 0
                for a in (self.occ, self.store, self.valid, self.bits)
            ]

    def query(self, pos, view):
        x, y, z = pos
        lo = x + 2 - R
        hi = x + H + R
        if self.mode in BACKENDS:
            if not (
                0 <= lo
                and hi <= X
                and view.shape == (23, Y, Z)
                and view.dtype == bool
                and view.flags.c_contiguous
            ):
                raise ValueError("Unexpected occupancy extent or coordinate")
            self.points[:, 1] = self.base[:, 1] + int(y)
            self.points[:, 2] = self.base[:, 2] + int(z)
            a, b, c, e = self.ptrs
            builds = KERNEL(
                BACKENDS.index(self.mode),
                view.ctypes.data,
                int(a + lo * Y * Z),
                int(b + lo * Y * Z) if b else 0,
                int(c + lo),
                int(e + lo * Y * 8) if e else 0,
                self.points.ctypes.data,
                len(self.points),
                self.output.ctypes.data,
            )
            return self.output, builds
        before = self.occ[lo:hi]
        dirty = np.flatnonzero(np.any(before != view, axis=(1, 2))) + lo
        before[:] = view
        ax = x + UNIQUE[:, 0]
        ay = QY + y
        az = QZ + z
        np.clip(ay, 0, Y - 1, out=ay)
        np.clip(az, 0, Z - 1, out=az)
        mode = self.mode
        count = 0
        if mode == "tree":
            pts = np.argwhere(before)
            if len(pts):
                q = np.column_stack((ax - lo, ay, az))
                dd = cKDTree(pts, balanced_tree=False, compact_nodes=False).query(
                    q, distance_upper_bound=R
                )[0]
                result = np.rint(np.minimum(dd, R) ** 2).astype(np.uint8)
            else:
                result = np.full(LEN, R * R, np.uint8)
            count = len(pts)
        elif mode == "dense":
            result = distance(before)[ax - lo, ay, az]
            count = len(before)
        elif mode == "slab":
            for i in dirty:
                self.valid[max(0, i - R + 1) : i + R] = False
            missing = np.flatnonzero(~self.valid[x + 1 : x + 1 + H]) + x + 1
            count = len(missing)
            if count:
                a, b = missing[0], missing[-1] + 1
                l = max(0, a - R + 1)
                self.store[a:b] = distance(self.occ[l : b + R - 1])[a - l : b - l]
                self.valid[a:b] = True
            result = self.store[ax, ay, az]
        else:
            raise ValueError(mode)
        result[(QY + y < 1) | (QY + y >= Y - 1) | (QZ + z < 1) | (QZ + z >= Z - 1)] = 0
        return result, count


class Tunnel:
    def __init__(self, seed, family):
        g = np.random.default_rng(seed)
        self.kind = family
        self.center = g.integers([-9, -7], [10, 8], (4, 2)) + START[1:]
        self.phase = g.uniform(0, 6.28, (4, 2))
        self.mask = np.zeros((X, Y, Z), bool)
        self.walls = [15, 30, 45, 60]
        if family == "storm":
            self.particles = g.integers([11, 2, 2], [68, Y - 2, Z - 2], (250, 3))
        if family == "clutter":
            for i in range(90):
                a, b, c = g.integers([10, 2, 2], [69, Y - 2, Z - 2])
                self.mask[a : a + 3, b - 2 : b + 2, c - 2 : c + 2] = True
        for i in (0, -1):
            self.mask[:, i, :] = True
            self.mask[:, :, i] = True

    def step(self, t):
        if self.kind == "storm":
            self.mask[:, 1:-1, 1:-1] = False
            pts = self.particles.copy()
            pts[:, 1] = 2 + (pts[:, 1] + t) % (Y - 4)
            self.mask[tuple(pts.T)] = True
        for j, x in enumerate(self.walls):
            y, z = self.center[j]
            if self.kind != "static":
                u, v = np.rint(3 * np.sin(self.phase[j] + 0.16 * t)).astype(int)
                y += u
                z += v
            self.mask[x] = (np.abs(GRID[0] - y) > 6) | (np.abs(GRID[1] - z) > 6)
        return self.mask


def choose(d):
    a = d[INV]
    safe = a >= 4
    prefix = safe.cumprod(1)
    merit = (
        prefix.sum(1) * 10000
        + (np.minimum(a, 25) * prefix).sum(1) * 2
        - (SLOPE * SLOPE).sum(1) * 2
    )
    k = int(merit.argmax())
    return DIR[k] if safe[k, 0] else np.zeros(3, int)


def episode(seed, family, mode, limit=0, audit=False):
    w = Tunnel(seed, family)
    pos = START.copy()
    init = time.perf_counter_ns()
    m = Geometry(mode)
    init_ns = time.perf_counter_ns() - init
    rows = []
    for t in range(88):
        start = time.perf_counter_ns()
        mask = w.step(t)
        x = pos[0]
        obs = mask[x + 2 - R : x + H + R].copy()
        a = time.perf_counter_ns()
        d, n = m.query(pos, obs)
        b = time.perf_counter_ns()
        move = choose(d)
        end = time.perf_counter_ns()
        late = bool(limit and end - a > limit)
        if audit:
            ref = distance(mask)
            q = UNIQUE + pos
            valid = (
                (q[:, 1] >= 1) & (q[:, 1] < Y - 1) & (q[:, 2] >= 1) & (q[:, 2] < Z - 1)
            )
            expected = np.zeros(LEN, np.uint8)
            expected[valid] = ref[tuple(q[valid].T)]
            np.testing.assert_array_equal(d, expected)
        nxt = pos if late else pos + move
        pts = np.argwhere(
            mask[
                max(0, x - 2) : x + 4,
                max(0, pos[1] - 3) : pos[1] + 4,
                max(0, pos[2] - 3) : pos[2] + 4,
            ]
        ) + np.maximum(0, pos - [2, 3, 3])
        v = nxt - pos
        delta = pts - pos
        f = np.clip((delta @ v) / max(1, v @ v), 0, 1)
        contact = int(np.any(((delta - f[:, None] * v) ** 2).sum(1) <= 1.5**2))
        rows.append(
            [
                t,
                *pos,
                *nxt,
                hashlib.blake2b(d, digest_size=16).hexdigest(),
                init_ns if t == 0 else 0,
                n,
                b - a,
                end - a,
                a - start,
                int(late),
                contact,
                *move,
            ]
        )
        pos = nxt
        if contact or pos[0] >= FINISH:
            break
    return rows
