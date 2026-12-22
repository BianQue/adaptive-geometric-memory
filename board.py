import csv
import sys
from pathlib import Path
import numpy as np
from contact import CAMERA_MM, TARGET_MM, capture, simulator, intersects, execute
from memory import tile_reader, build, plan, decide, YY, XX, distance, bounds
from scenes import Query, oracle

CAP = 65536


def scan(boxes, side, pitch, ty=0, tx=0):
    z = np.full((side,side), CAMERA_MM, dtype=np.uint16)
    x,y,a,b,h = boxes.T
    i = np.maximum(np.ceil((y-b)/pitch).astype(int)-ty*side, 0)
    j = np.maximum(np.ceil((x-a)/pitch).astype(int)-tx*side, 0)
    k = np.minimum(np.floor((y+b)/pitch).astype(int)+1-ty*side, side)
    l = np.minimum(np.floor((x+a)/pitch).astype(int)+1-tx*side, side)
    for t in np.flatnonzero((i < k) & (j < l)):
        area = z[i[t]:k[t], j[t]:l[t]]
        np.minimum(area, int(CAMERA_MM-h[t]), out=area)
    return z


def scale(q, factor):
    return Query(q.y*factor, q.x*factor, q.radius*factor+2, q.reach)


def cache_plan(q, indices):
    work = plan([q], None, "local")[0]
    seen = [key for key in work.tiles if key in indices]
    if not seen:
        return work.tiles
    y, x = np.array(seen).T[...,None]*16
    y -= q.y
    x -= q.x
    lo, hi, wy, wx, sy, sx = bounds(np.array([indices[key] for key in seen]), "zeros")
    if ((hi <= q.reach) & (distance(y+wy, x+wx, sy, sx, True) <= q.radius**2)).any():
        return None
    gy, gx = np.mgrid[0:16:8, 0:16:8].reshape(2, -1)
    clear = ~((lo <= q.reach) & (distance(y+gy, x+gx, 8, 8) <= q.radius**2)).any(-1)
    skip = {key for key, free in zip(seen, clear) if free}
    return [key for key in work.tiles if key not in skip]


class Sensor:
    def __init__(self, boxes, policy, cap=CAP):
        self.cap = cap
        self.policy = policy
        self.tiles = {}
        self.indices = {}
        self.used = 0
        self.boxes = boxes
        if policy in ("uniform", "full","uniform1"):
            n = 1024 if policy == "full" else int(np.sqrt(cap))
            self.grid = scan(boxes, n, 512/n)
            self.used = n*n

    def check(self, q):
        if self.policy == "uniform1":
            y,x = q.y*2,q.x*2
            radius = 2*q.radius+.5
            r = int(radius)
            yy,xx = np.ogrid[-r:r+1,-r:r+1]
            return bool(self.grid[y-r:y+r+1,x-r:x+r+1][yy**2+xx**2<=radius**2].min()>q.reach)
        if self.policy == "window":
            if self.used == 0:
                self.oy = min(768,max(0,q.y*8-128))
                self.ox = min(768,max(0,q.x*8-128))
                shifted = self.boxes.copy()
                shifted[:,0] -= self.ox*.5
                shifted[:,1] -= self.oy*.5
                self.grid = scan(shifted,256,.5)
                self.used = CAP
            q = scale(q,8)
            y,x = q.y-self.oy,q.x-self.ox
            if min(y,x,255-y,255-x)<q.radius:
                return False
            return oracle(self.grid,Query(y,x,q.radius,q.reach))>q.reach
        if self.policy in ("uniform", "full"):
            return oracle(self.grid, scale(q, len(self.grid)//128)) > q.reach
        q = scale(q, 8)
        work = cache_plan(q, self.indices)
        if work is None:
            return False
        if self.policy == "known":
            work = sorted(work, key=lambda k: k not in self.tiles)
        for key in work:
            tile = self.tiles.get(key)
            if tile is None:
                if self.used+256 > self.cap:
                    return None
                tile = scan(self.boxes, 16, .5, *key)
                self.used += 256
                if self.policy in ("cache","known"):
                    self.tiles[key] = tile
                if self.policy == "summary":
                    self.indices[key] = build(tile, "zeros")[0,0]
            ty, tx = key
            mask = (YY+ty*16-q.y)**2+(XX+tx*16-q.x)**2 <= q.radius**2
            if (tile[mask] <= q.reach).any():
                return False
        return True

    def payload(self):
        if self.policy in ("uniform", "full","window","uniform1"):
            return self.grid.nbytes
        return 512*len(self.tiles)+8*len(self.indices)


def setup(seed, kind, shift=None):
    rng = np.random.default_rng(seed)
    boxes = rng.uniform([20,20,4,4,45], [492,492,31,31,205], size=(36,5))
    boxes[:12, 2] = .45
    if shift=="sliver":
        boxes[:12,2] = .10
    sensed = boxes.copy()
    if shift=="bias":
        sensed[:,0] += 1.5+.02*boxes[:,4]
    coarse = capture(sensed)
    code = build(coarse, "zeros")
    r = int(rng.integers(4,11))
    model, data = simulator(boxes, r)
    locations = rng.integers(16,112,(8,5,2))
    if kind == "cluster":
        locations = (locations[0]+rng.integers(-4,5,locations.shape)).clip(16,111)
    if kind == "mixed":
        locations[1::2] = (locations[0]+rng.integers(-4,5,(4,5,2))).clip(16,111)
    all_q = [Query(int(y), int(x), r, CAMERA_MM-TARGET_MM) for y,x in locations.reshape(-1,2)]
    legal = [decide(q,w,tile_reader(coarse))[0] for q,w in zip(all_q,plan(all_q,code,"zeros"))]
    return boxes,sensed,model,data,all_q,legal


def trial(seed, kind, shift=None, cap=CAP, only=None):
    boxes,sensed,model,data,all_q,legal = setup(seed,kind,shift)
    names = ("uniform","forget","summary","cache","known","full") if shift is None else ("window","summary","uniform","full")
    if shift=="cap":
        names = ("known","summary","uniform","forget","full")
    if only is not None:
        names = only
    methods = {m: Sensor(sensed,m,cap) for m in names}
    for step in range(8):
        qs = all_q[step*5:step*5+5]
        available = any(not intersects(boxes,q) for q in qs)
        for m, sensor in methods.items():
            pick, hit, exhausted = -1, False, False
            for j,q in enumerate(qs):
                if m=="window" and sensor.used==0:
                    sensor.check(q)
                if not legal[step*5+j]:
                    continue
                ok = sensor.check(q)
                if ok is None:
                    exhausted = True
                    break
                if m not in ("full","uniform","window") and "full" in methods:
                    assert ok == methods["full"].check(q)
                if ok:
                    pick = j
                    hit = execute(model,data,q)
                    assert hit == intersects(boxes,q)
                    break
            yield (seed,kind,step,m,pick,int(hit),int(available),int(exhausted),sensor.used,sensor.payload())


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
    with (out/"board.csv").open("w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow("seed kind step method pick hit possible exhausted samples payload".split())
        for seed in range(83001,83065):
            for kind in ("cluster","uniform"):
                wr.writerows(trial(seed,kind))
