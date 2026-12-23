"""Every persistent index entry is one uint64 for 256 depth samples."""
from dataclasses import dataclass
import numpy as np
from scenes import Query

METHODS = ("local", "min4", "split8", "split16", "point10", "adaptive")
EXTRA = ("half", "point12", "zeros")
U = np.uint64


def cells(depth, height, width):
    h, w = depth.shape
    return (depth.reshape(h//16, 16//height, height, w//16, 16//width, width)
            .transpose(0, 3, 1, 4, 2, 5).reshape(h//16, w//16, -1, height*width))


def interleave(y, x):
    return sum((((y >> i) & 1) << (2*i+1)) | (((x >> i) & 1) << (2*i)) for i in range(3))


def pack_adaptive(values, positions):
    z = values.astype(U)
    anchor = z.argmin(-1).astype(U)
    base = z.min(-1)
    delta = z - base[..., None]
    width = np.ceil(np.log2(delta.max(-1).astype(float)+1)).astype(U)
    b = np.minimum((42-3*np.minimum(width, U(14)))//4, U(6))
    raw = (z << np.arange(0, 60, 15, dtype=U)).sum(-1)
    code = (U(1) << U(63)) | anchor | (width << U(2)) | (base << U(6))
    for j in range(3):
        idx = ((anchor + j + 1) % 4).astype(int)
        code |= np.take_along_axis(delta, idx[..., None], -1)[..., 0] << (21+j*width)
    loc = interleave(positions // 8, positions % 8).astype(U)
    for j in range(4):
        code |= (loc[..., j] >> (6-b)) << (21+3*width+j*b)
    return np.where(b == 0, raw, code)


def unpack_adaptive(code):
    anchor = code & U(3)
    width = (code >> U(2)) & U(15)
    base = (code >> U(6)) & U(32767)
    coded = (code >> U(63)) != 0
    width = np.where(coded, width, U(0))
    b = np.where(coded, np.minimum((42-3*width)//4, U(6)), U(0))
    z, loc = [], []
    for j in range(4):
        rank = (j + 4 - anchor) % 4
        offset = 21+width*(np.maximum(rank, U(1))-1)
        residual = (code >> offset) & ((U(1) << width)-1)
        raw = (code >> U(15*j)) & U(32767)
        z.append(np.where(coded, base+np.where(rank == 0, U(0), residual), raw))
        prefix = (code >> (21+3*width+j*b)) & ((U(1) << b)-1)
        loc.append(prefix << (6-b))
    return np.stack(z, -1).astype(int), np.stack(loc, -1).astype(int), b.astype(int)


def mask_fields(mask):
    missing = (mask[:, None] >> np.arange(4, dtype=U)) & U(1)
    nz = 4-missing.sum(-1)
    extra = (55-15*nz-6*(4-nz))//np.maximum(U(1), nz)
    b = np.where(missing != 0, U(6), np.minimum(U(6), extra[:, None]))
    off = 8+15*(((1-missing).cumsum(-1))-(1-missing))
    pos = 8+15*nz[:, None]+b.cumsum(-1)-b
    return missing, b, off, pos


def pack_zeros(z, p):
    code = pack_adaptive(z, p)
    mask = ((z == 0).astype(U) << np.arange(4, dtype=U)).sum(-1)
    ix = mask != 0
    missing, b, off, pos = mask_fields(mask[ix])
    _, _, old = unpack_adaptive(code[ix])
    header = (U(1) << U(63)) | U(14 << 2) | (mask[ix] & 3) | ((mask[ix] >> U(2)) << U(6))
    value = (z[ix].astype(U) << off).sum(-1)
    loc = interleave(p[ix]//8, p[ix] % 8).astype(U)
    prefix = ((loc >> (6-b)) << pos).sum(-1)
    code[ix] = np.where(b.min(-1) >= old, header | value | prefix, code[ix])
    return code


def unpack_zeros(code):
    z, loc, k = unpack_adaptive(code)
    b = np.repeat(k[:, None], 4, axis=1)
    ix = ((code >> U(63)) == 1) & (((code >> U(2)) & 15) == 14)
    c = code[ix]
    mask = (c & 3) | ((c >> U(4)) & 12)
    holes, bits, off, pos = mask_fields(mask)
    z[ix] = np.where(holes, U(0), (c[:, None] >> off) & U(32767))
    b[ix] = bits
    loc[ix] = ((c[:, None] >> pos) & ((U(1) << bits)-1)) << (6-bits)
    return z, loc, b


def grid(method):
    return {"split8": (8, 4), "split16": (4, 4)}.get(method, (8, 8))


def edges(bits):
    n = 2**bits
    return np.r_[0, np.floor(np.geomspace(1, 32768, n)).astype(int)[:-1], 32768]


def point_bins(method):
    if method == "point_near":
        return np.r_[np.arange(1024), 32768]
    return edges(10)


def build(depth, method):
    if depth.dtype != np.uint16 or depth.max() > 32767 or any(n % 16 for n in depth.shape):
        raise ValueError("Expected a tile-aligned uint16 depth image in [0,32767]")
    if method not in METHODS+EXTRA+("point_near",):
        raise ValueError(method)
    if method == "local":
        return None
    a = cells(depth, *grid(method))
    z = a.min(-1)
    if method == "adaptive":
        return pack_adaptive(z, a.argmin(-1))
    if method == "zeros":
        return pack_zeros(z, a.argmin(-1))
    bits = 64 // z.shape[-1]
    if method == "half":
        z = (z << 1) | (a.argmin(-1) >> 5)
    elif method == "point12":
        p = a.argmin(-1)
        z = ((np.searchsorted(edges(12), z, side="right")-1) << 4) | (interleave(p//8, p%8) >> 2)
    elif method != "min4":
        bins = point_bins(method) if method in ("point10", "point_near") else edges(bits)
        z = np.searchsorted(bins, z, side="right")-1
        if method in ("point10", "point_near"):
            z = (z << 6) | a.argmin(-1)
    return (z.astype(U) << np.arange(0, 64, bits, dtype=U)).sum(-1)


def bounds(code, method):
    h, w = grid(method)
    oy, ox = (np.arange(256//(h*w)) // (16//w))*h, (np.arange(256//(h*w)) % (16//w))*w
    if method in ("adaptive", "zeros"):
        if method == "adaptive":
            lo, idx, b = unpack_adaptive(code)
            b = b[:, None]
        else:
            lo, idx, b = unpack_zeros(code)
        y = sum(((idx >> (j*2+1)) & 1) << j for j in range(3))
        x = sum(((idx >> (j*2)) & 1) << j for j in range(3))
        sy, sx = 8 >> ((b+1)//2), 8 >> (b//2)
        return lo, lo, oy+y, ox+x, sy, sx
    bits = 64//len(oy)
    d = ((code[:, None] >> np.arange(0, 64, bits, dtype=U)) & U((1<<bits)-1)).astype(int)
    if method == "min4":
        return d, d, oy, ox, h, w
    if method == "half":
        return d >> 1, d >> 1, oy+(d % 2)*4, ox, 4, 8
    if method == "point12":
        bins = edges(12)
        y = ((d >> 3) & 1)*4+((d >> 1) & 1)*2
        x = ((d >> 2) & 1)*4+(d & 1)*2
        return bins[d >> 4], bins[(d >> 4)+1]-1, oy+y, ox+x, 2, 2
    if method in ("point10", "point_near"):
        bins = point_bins(method)
        return bins[d >> 6], bins[(d >> 6)+1]-1, oy+(d % 64)//8, ox+d % 8, 1, 1
    bins = edges(bits)
    return bins[d], bins[d+1]-1, oy, ox, h, w


def distance(y, x, h, w, far=False):
    if far:
        return np.maximum(abs(y), abs(y+h-1))**2 + np.maximum(abs(x), abs(x+w-1))**2
    return np.maximum(0, np.maximum(y, 1-h-y))**2 + np.maximum(0, np.maximum(x, 1-w-x))**2


@dataclass(frozen=True)
class Plan:
    blocked: bool
    tiles: tuple
    indexed: int


def plan(queries, index, method, order="risk"):
    ys, xs, rs, zs = np.array([(q.y, q.x, q.radius, q.reach) for q in queries]).T
    n = 1+(rs.max()+15)//16
    dy, dx = np.mgrid[-n:n+1, -n:n+1].reshape(2, -1)
    ty, tx = ys[:, None]//16+dy, xs[:, None]//16+dx
    d = distance(ty*16-ys[:, None], tx*16-xs[:, None], 16, 16)
    qi, k = np.where(d <= rs[:, None]**2)
    iy, ix = ty[qi, k], tx[qi, k]
    centre = d[qi, k]
    count = np.bincount(qi, minlength=len(queries))
    blocked = np.zeros(len(queries), dtype=bool)
    rank = centre
    keep = np.ones(len(qi), dtype=bool)
    if index is not None:
        h, w = grid(method)
        gy, gx = np.mgrid[0:16:h, 0:16:w].reshape(2, -1)
        y = (iy*16-ys[qi])[:, None]
        x = (ix*16-xs[qi])[:, None]
        r2, z = rs[qi, None]**2, zs[qi, None]
        lo, hi, wy, wx, sy, sx = bounds(index[iy, ix], method)
        overlap = distance(y+gy, x+gx, h, w) <= r2
        hit = ((hi <= z) & (distance(y+wy, x+wx, sy, sx, True) <= r2)).any(-1)
        blocked[qi[hit]] = True
        risk = np.where(overlap, lo, 32768).min(-1)
        keep = ~blocked[qi] & (risk <= zs[qi])
        if order == "risk":
            rank = risk
    perm = np.lexsort((centre, rank, qi))
    candidates = [[] for _ in queries]
    for j in perm[keep[perm]]:
        candidates[qi[j]].append((int(iy[j]), int(ix[j])))
    return [Plan(bool(b), tuple(t), int(c)) for b, t, c in zip(blocked, candidates, count)]


YY, XX = np.mgrid[:16, :16]


def decide(q: Query, work: Plan, read, budget=None):
    if work.blocked:
        return False, 0
    for i, (ty, tx) in enumerate(work.tiles):
        if i == budget:
            return None, i
        patch = read(ty, tx)
        mask = (YY+ty*16-q.y)**2 + (XX+tx*16-q.x)**2 <= q.radius**2
        if (patch[mask] <= q.reach).any():
            return False, i+1
    return True, len(work.tiles)


def tile_reader(depth):
    return lambda y, x: depth[y*16:y*16+16, x*16:x*16+16]
