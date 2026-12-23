import csv
import sys
from pathlib import Path
import mujoco as mj
import numpy as np
from memory import build, plan, decide, tile_reader
from scenes import Query, oracle

PITCH_MM = 4
CAMERA_MM = 400
TARGET_MM = 80
PIX = np.arange(128)*PITCH_MM


def capture(boxes):
    z = np.full((128, 128), CAMERA_MM, dtype=np.uint16)
    for x, y, a, b, h in boxes:
        mask = np.ix_(abs(PIX-y) <= b, abs(PIX-x) <= a)
        z[mask] = np.minimum(z[mask], int(CAMERA_MM-h))
    return z


def simulator(boxes, r):
    geoms = "".join(f'<geom type="box" pos="{x/1000} {y/1000} {h/2000}" '
                    f'size="{a/1000} {b/1000} {h/2000}"/>' for x,y,a,b,h in boxes)
    xml = f"""<mujoco><option gravity="0 0 0" timestep=".002"/>
    <worldbody>{geoms}<body pos="0 0 .42">
    <joint type="slide" axis="1 0 0"/><joint type="slide" axis="0 1 0"/>
    <joint type="slide" axis="0 0 -1"/>
    <geom type="cylinder" size="{r*PITCH_MM/1000} .02" mass=".2"/>
    </body></worldbody></mujoco>"""
    model = mj.MjModel.from_xml_string(xml)
    return model, mj.MjData(model)


def execute(model, d, q):
    mj.mj_resetData(model, d)
    d.qpos[:2] = [q.x*PITCH_MM/1000, q.y*PITCH_MM/1000]
    d.qvel[2] = 1
    for _ in range(160):
        mj.mj_step(model, d)
        if d.ncon:
            return True
    mj.mj_forward(model, d)
    return d.ncon > 0


def intersects(boxes, q):
    x,y,a,b,h = boxes.T
    dx = np.maximum(abs(x-q.x*PITCH_MM)-a, 0)
    dy = np.maximum(abs(y-q.y*PITCH_MM)-b, 0)
    return bool((((dx*dx+dy*dy)<(q.radius*PITCH_MM)**2) & (h>TARGET_MM)).any())


def rescan(boxes, q, pitch):
    radius = q.radius*PITCH_MM
    k = int(np.ceil(radius/pitch))+2
    axis = np.arange(-k,k+1)*pitch
    z = np.full((len(axis),len(axis)), CAMERA_MM, dtype=np.uint16)
    for x,y,a,b,h in boxes:
        cols = abs(axis+q.x*PITCH_MM-x) <= a
        rows = abs(axis+q.y*PITCH_MM-y) <= b
        if cols.any() and rows.any():
            mask = np.ix_(rows, cols)
            z[mask] = np.minimum(z[mask], int(CAMERA_MM-h))
    iy,ix = np.where(axis[None,:]**2+axis[:,None]**2 <= (radius+pitch*np.sqrt(2))**2)
    xyz = np.stack([axis[ix],axis[iy],CAMERA_MM-z[iy,ix].astype(int)],axis=1)
    return xyz[:,2].max()<TARGET_MM, z.size


def episode(seed, thin, guard):
    rng = np.random.default_rng(seed)
    r = int(rng.integers(4, 11))
    margin = 0
    for step in range(4):
        boxes = rng.uniform([20,20,4,4,45], [492,492,31,31,205], size=(36,5))
        if thin:
            boxes[:12,2] = .45
        depth = capture(boxes)
        index = build(depth, "zeros")
        if guard == "fixed":
            margin = 2
        locations = rng.integers(16, 112, size=(5,2))
        qs = [Query(int(y), int(x), r+margin, CAMERA_MM-TARGET_MM) for y,x in locations]
        candidates = plan(qs, index, "zeros")
        choice, reads, samples = -1, 0, 0
        for i, (q,w) in enumerate(zip(qs, candidates)):
            clear, used = decide(q, w, tile_reader(depth))
            assert clear == (oracle(depth, q)>q.reach)
            reads += used
            if clear and guard in ("scan2", "scan05"):
                clear, added = rescan(boxes, q, 2 if guard == "scan2" else .5)
                samples += added
            if clear:
                choice = i
                break
        original = [Query(q.y, q.x, r, q.reach) for q in qs]
        hit = wrong = False
        possible = any(not intersects(boxes,q) for q in original)
        if choice >= 0:
            selected = original[choice]
            hit = execute(*simulator(boxes, r), selected)
            wrong = hit != intersects(boxes, selected)
        yield (seed, thin, guard, step, margin, r, choice, reads, int(possible), int(hit), int(wrong), samples)
        if guard == "feedback" and hit:
            margin = 2


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv)>1 else "results")
    with (out/"contact.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("seed thin guard step margin radius pick reads possible hit mismatch samples".split())
        for thin in (0,1):
            for seed in range(256):
                for guard in ("nominal", "fixed", "feedback", "scan2", "scan05"):
                    writer.writerows(episode(seed+65001, thin, guard))
