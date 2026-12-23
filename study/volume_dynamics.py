import csv
import gzip
import hashlib
import random
import sys
import time
from pathlib import Path

import mujoco as mj
import numpy as np

from volume import FINISH, START, Geometry, Tunnel, choose


def scene():
    blocks = "".join(
        f'<body mocap="true"><geom size=".05 {h} {k}" type="box" contype="2" conaffinity="1"/></body>'
        for _ in range(4)
        for h, k in [(2.4, 1.8), (2.4, 1.8), (0.65, 1.8), (0.65, 1.8)]
    )
    sides = "".join(
        f'<geom pos="{x} {y} {z}" type="box" size="5 {h} {k}" contype="2" conaffinity="1"/>'
        for x, y, z, h, k in [
            (4, 0, 1.75, 0.05, 2),
            (4, 4.7, 1.75, 0.05, 2),
            (4, 2.35, 0, 2.4, 0.05),
            (4, 2.35, 3.5, 2.4, 0.05),
        ]
    )
    joints = "".join(
        f'<joint type="slide" axis="{s}" damping="20"/>'
        for s in ("1 0 0", "0 1 0", "0 0 1")
    )
    xml = f'<mujoco><option gravity="0 0 0" timestep="0.01"/><worldbody>{sides}{blocks}<body>{joints}<geom type="sphere" size=".115" mass="1" contype="1" conaffinity="2"/></body></worldbody></mujoco>'
    return mj.MjModel.from_xml_string(xml)


def gates(w, t):
    offsets = np.rint(3 * np.sin(w.phase + 0.16 * t))
    yz = 0.1 * (w.center + offsets)
    out = np.zeros((4, 4, 3))
    out[:, :, 0] = np.array(w.walls)[:, None] * 0.1
    out[:, 0, 1] = yz[:, 0] - 3.05
    out[:, 1, 1] = yz[:, 0] + 3.05
    out[:, :2, 2] = 1.75
    out[:, 2:, 1] = yz[:, 0, None]
    out[:, 2, 2] = yz[:, 1] - 2.45
    out[:, 3, 2] = yz[:, 1] + 2.45
    return out.reshape(-1, 3)


def run_episode(
    model,
    seed,
    method,
    budget,
    fallback,
    forced=None,
    intervention=None,
    *,
    timed_edits=False,
    rollback=False,
    scheduler=None,
):
    d = mj.MjData(model)
    d.qpos[:] = START * 0.1
    world = Tunnel(seed, "moving")
    geo = Geometry(method) if scheduler is None else scheduler
    last = np.zeros(3, int)
    log = []
    for tick in range(95):
        d.mocap_pos[:] = gates(world, tick)
        mask = world.step(tick)
        pos = np.rint(10 * d.qpos).astype(int)
        x = pos[0]
        obs = mask[x - 4 : x + 19].copy()
        if intervention is not None:
            intervention.observe(tick, pos, obs)
        if rollback:
            snapshot = geo.occ.copy(), geo.store.copy(), geo.valid.copy()
        start = time.perf_counter_ns()
        dist, n = geo.query(pos, obs)
        proposal = choose(dist) if dist is not None else None
        elapsed = time.perf_counter_ns() - start
        late = (
            bool(budget and elapsed > budget * 1000) if forced is None else forced[tick]
        )
        if scheduler is not None:
            late = dist is None
        elif timed_edits:
            late = bool(tick and late)
        elif intervention is not None:
            late = intervention.deliver(tick, dist, n)
        if rollback and late:
            geo.occ[:], geo.store[:], geo.valid[:] = snapshot
        cmd = (
            proposal
            if not late
            else (last if fallback == "coast" else np.zeros(3, int))
        )
        last = cmd
        d.qfrc_applied[:] = 20 * cmd
        for j in range(10):
            mj.mj_step(model, d)
            if d.ncon:
                break
        during = bool(d.ncon)
        mj.mj_forward(model, d)
        contact = bool(d.ncon or during)
        goal = bool(not contact and d.qpos[0] >= FINISH * 0.1)
        log.append(
            [
                tick,
                *pos,
                *(proposal if proposal is not None else [None] * 3),
                *cmd,
                int(late),
                elapsed,
                n,
                *d.qpos,
                *d.qvel,
                int(contact),
                int(goal),
                hashlib.blake2b(dist, digest_size=16).hexdigest()
                if dist is not None
                else None,
            ]
        )
        if goal or contact:
            break
    return log


def experiment(out, pilot=False):
    out.mkdir(exist_ok=False, parents=True)
    model = scene()
    rng = random.Random(86532)
    jobs = [
        (s, u, f)
        for s in (range(4) if pilot else range(2200, 2224))
        for u in [0, 100, 130, 1000]
        for f in (["brake", "coast"] if u in [100, 130] else ["brake"])
    ]
    for m in ["cache", "rebuild"]:
        run_episode(model, 0, m, 0, "brake")
    with (
        (out / "episodes.csv").open("w", newline="") as f,
        gzip.open(out / "steps.csv.gz", "wt", newline="", compresslevel=2) as g,
    ):
        a = csv.writer(f, lineterminator="\n")
        b = csv.writer(g, lineterminator="\n")
        keys = ["seed", "rep", "us", "fallback", "method"]
        a.writerow(keys + ["ticks", "goal", "contact", "missed", "ns", "final_x"])
        b.writerow(
            keys
            + [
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
                "ns",
                "builds",
                "qx",
                "qy",
                "qz",
                "vx",
                "vy",
                "vz",
                "contact",
                "goal",
                "checksum",
            ]
        )
        for rep in range(1, 2 if pilot else 6):
            rng.shuffle(jobs)
            for s, u, fb in jobs:
                control = None
                for method in rng.sample(["cache", "rebuild"], 2):
                    key = [s, rep, u, fb, method]
                    r = run_episode(model, s, method, u, fb)
                    if not u:
                        x = [j[:11] + j[13:] for j in r]
                        assert control is None or control == x
                        control = x
                    b.writerows(key + row for row in r)
                    a.writerow(
                        key
                        + [
                            len(r),
                            r[-1][-2],
                            r[-1][-3],
                            sum(x[10] for x in r),
                            sum(x[11] for x in r),
                            r[-1][13],
                        ]
                    )
            f.flush()
            print("MuJoCo pass", rep, flush=True)


if __name__ == "__main__":
    experiment(Path(sys.argv[1]), "--pilot" in sys.argv)
