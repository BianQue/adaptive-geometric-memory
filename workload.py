from dataclasses import dataclass

import numpy as np

from memory import XX, YY, cells, distance
from scenes import Query, seed

LIMIT = 32768
GRID = np.r_[
    0,
    1,
    np.arange(8, 6145, 8),
    np.arange(6208, 12289, 64),
    np.arange(12800, LIMIT, 512),
    LIMIT,
]


def workload(previous, name, n=512, law="track"):
    rng = np.random.default_rng(seed("cut-v1:" + name))
    r = rng.permutation(np.resize([5, 11, 23, 47], n))
    y, x = (rng.integers(r, m - r) for m in previous.shape)
    d = previous[y, x].astype(int)
    t = np.where(d == 0, 2000, d) + rng.integers(-48, 49, n)
    if law == "shift":
        t = rng.integers(400, 6001, n)
    if law == "planes":
        t = rng.choice([600, 900, 1200, 1500, 1800, 2100, 2400, 2700], n)
    return [Query(*map(int, row)) for row in zip(y, x, r, np.clip(t, 1, 32766))]


@dataclass
class Intervals:
    q: np.ndarray
    left: np.ndarray
    right: np.ndarray
    size: int

    def reads(self, edges):
        bins = np.searchsorted(edges, np.stack([self.left, self.right]), side="right")
        return np.bincount(self.q[bins[0] == bins[1]], minlength=self.size)

    def tail(self, budget):
        order = np.lexsort((self.right, self.q))
        _ids, start, count = np.unique(
            self.q[order], return_index=True, return_counts=True
        )
        i = order[start[count > budget] + budget]
        return Intervals(self.q[i], self.left[i], self.right[i], self.size)


def validate_depth(z):
    if (
        z.dtype != np.uint16
        or z.ndim != 2
        or any(n % 16 for n in z.shape)
        or z.max() >= LIMIT
    ):
        raise ValueError("Expected a tile-aligned 15-bit depth raster")


def trace(z, questions, bits=6):
    validate_depth(z)
    if any(q.reach < 0 or q.reach >= LIMIT - 1 for q in questions):
        raise ValueError("Threshold outside supported range")
    y, x, r, t = np.array([(q.y, q.x, q.radius, q.reach) for q in questions]).T
    n = (max(r) + 15) // 16
    dy, dx = np.mgrid[-n : n + 1, -n : n + 1].reshape(2, -1)
    ty, tx = y[:, None] // 16 + dy, x[:, None] // 16 + dx
    dist = distance(16 * ty - y[:, None], 16 * tx - x[:, None], 16, 16)
    j, k = np.where(dist <= r[:, None] ** 2)
    order = np.lexsort((dist[j, k], j))
    j, k = j[order], k[order]
    iy, ix = ty[j, k], tx[j, k]
    a, b = (iy * 16 - y[j])[:, None], (ix * 16 - x[j])[:, None]
    gy, gx = np.mgrid[:16:8, :16:8].reshape(2, -1)
    c = cells(z, 8, 8)
    minimum = c.min(-1)[iy, ix].astype(int)
    pos = c.argmin(-1)[iy, ix]
    scale = 8 >> (bits // 2)
    hit = (
        distance(
            a + gy + pos // 8 // scale * scale,
            b + gx + pos % 8 // scale * scale,
            scale,
            scale,
            True,
        )
        <= r[j, None] ** 2
    )
    overlap = distance(a + gy, b + gx, 8, 8) <= r[j, None] ** 2
    cert = np.full(len(t), LIMIT)
    np.minimum.at(cert, j, np.where(hit, minimum, LIMIT).min(1))
    low = np.where(overlap, minimum, LIMIT).min(1)
    patch = z[16 * iy[:, None] + YY.ravel(), 16 * ix[:, None] + XX.ravel()]
    inside = (a + YY.ravel()) ** 2 + (b + XX.ravel()) ** 2 <= r[j, None] ** 2
    blocks = ((patch <= t[j, None]) & inside).any(1)
    first = np.full(len(y), len(j))
    np.minimum.at(first, j[blocks], np.flatnonzero(blocks))
    eligible = np.arange(len(j)) <= first[j]
    return Intervals(
        j[eligible],
        np.minimum(t, cert)[j[eligible]],
        np.maximum(low, (t + (cert <= t))[j])[eligible],
        len(y),
    )


def pool(traces):
    shift = np.cumsum([0] + [w.size for w in traces])
    return Intervals(
        np.concatenate([w.q + i for w, i in zip(traces, shift)]),
        np.concatenate([w.left for w in traces]),
        np.concatenate([w.right for w in traces]),
        int(shift[-1]),
    )


def fit(w, bins, grid=GRID):
    if not 1 <= bins < len(grid):
        raise ValueError("invalid bin count")
    if w.q.size >= 2**27:
        raise ValueError("split the training batch")
    lo, hi = np.searchsorted(grid, [w.left, w.right], side="right") - 1
    m = len(grid)
    cost = np.zeros((m, m), dtype=np.int32)
    np.add.at(cost, (hi + 1, lo), 1)
    np.cumsum(cost, axis=0, out=cost)
    np.cumsum(cost[:, ::-1], axis=1, out=cost[:, ::-1])
    inf = 2**28
    cost[np.triu_indices(m)] = inf
    prev = cost[:, 0].copy()
    back = np.zeros((bins + 1, m), dtype=np.int32)
    for h in range(2, bins + 1):
        values = cost[h:, h - 1 :] + prev[None, h - 1 :]
        back[h, h:] = values.argmin(axis=1) + h - 1
        prev[h:] = values.min(axis=1)
    path = [m - 1]
    for h in range(bins, 1, -1):
        path.append(back[h, path[-1]])
    cuts = grid[[0] + path[::-1]].astype(np.uint16)
    assert w.reads(cuts).sum() == prev[-1]
    return cuts


def quantiles(values, bins):
    v = np.asarray(values)
    if not np.any(v > 0):
        return uniform(1, 4000, bins)
    inner = np.quantile(v[v > 0], np.arange(1, bins - 1) / (bins - 1), method="nearest")
    return np.r_[0, 1, inner, LIMIT].astype(np.uint16)


def uniform(lo, hi, bins):
    return np.r_[0, 1, np.linspace(lo, hi, bins - 2), LIMIT].astype(np.uint16)


def pack(z, edges, bits=6):
    validate_depth(z)
    v = cells(z, 8, 8)
    width = max(1, (len(edges) - 2).bit_length() + bits)
    if width > 16 or bits not in (0, 2, 4, 6):
        raise ValueError("unsupported layout")
    pos = v.argmin(-1)
    side = 1 << (bits // 2)
    scale = 8 // side
    pos = pos // 8 // scale * side + (pos % 8) // scale
    fields = ((np.searchsorted(edges, v.min(-1), side="right") - 1) << bits) | pos
    words = (
        fields.astype(np.uint64) << np.arange(0, 4 * width, width, dtype=np.uint64)
    ).sum(-1)
    return (
        words.astype("<u8")
        .view(np.uint8)
        .reshape(*words.shape, 8)[..., : (4 * width + 7) // 8]
        .copy()
    )


def query(code, edges, questions, reader, risk=False, bits=6):
    y, x, r, t = np.array([(q.y, q.x, q.radius, q.reach) for q in questions]).T
    n = (max(r) + 15) // 16
    dy, dx = np.mgrid[-n : n + 1, -n : n + 1].reshape(2, -1)
    ty, tx = y[:, None] // 16 + dy, x[:, None] // 16 + dx
    dist = distance(16 * ty - y[:, None], 16 * tx - x[:, None], 16, 16)
    j, k = np.where(dist <= r[:, None] ** 2)
    iy, ix = ty[j, k], tx[j, k]
    a, b = (iy * 16 - y[j])[:, None], (ix * 16 - x[j])[:, None]
    gy, gx = np.mgrid[:16:8, :16:8].reshape(2, -1)
    raw = code[iy, ix].astype(np.uint64)
    word = (raw << np.arange(0, 8 * raw.shape[-1], 8, dtype=np.uint64)).sum(-1)
    width = max(1, (len(edges) - 2).bit_length() + bits)
    vals = (
        (word[:, None] >> np.arange(0, 4 * width, width, dtype=np.uint64))
        & ((1 << width) - 1)
    ).astype(int)
    start = edges[vals >> bits]
    end = edges[(vals >> bits) + 1]
    side = 1 << (bits // 2)
    pos = vals % (1 << bits)
    scale = 8 // side
    inside = (
        distance(
            a + gy + (pos // side) * scale,
            b + gx + (pos % side) * scale,
            scale,
            scale,
            True,
        )
        <= r[j, None] ** 2
    )
    blocked = np.zeros(len(y), dtype=bool)
    blocked[j[(inside & (end <= t[j, None] + 1)).any(-1)]] = True
    overlap = distance(a + gy, b + gx, 8, 8) <= r[j, None] ** 2
    low = np.where(overlap, start, LIMIT).min(-1)
    use = np.flatnonzero(~blocked[j] & (low <= t[j]))
    keys = [dist[j[use], k[use]], j[use]]
    if risk:
        keys.insert(1, low[use])
    counts = np.zeros(len(y), dtype=int)
    for i in use[np.lexsort(keys)]:
        u = j[i]
        if blocked[u]:
            continue
        patch = reader(iy[i], ix[i])
        counts[u] += 1
        mask = (YY + a[i, 0]) ** 2 + (XX + b[i, 0]) ** 2 <= r[u] ** 2
        blocked[u] = (patch[mask] <= t[u]).any()
    return counts, blocked, len(j)
