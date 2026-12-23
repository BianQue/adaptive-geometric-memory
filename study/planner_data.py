import hashlib
import io
import json
import zipfile
from pathlib import Path
from urllib.request import urlopen

import numpy as np

ROOT = Path("data/planner")
SITES = ["intel", "fr079", "mit", "ipblab"]
HASH = {
    "2dslam": "ce1971c8bb414bad95c194d161927b1f15a05ca6c488e7a0a15ec6925103765c",
    "ipblab": "e554004646b05a16a9bc7858bf1176bc412ebe814ef1256a1e6eeadc61e77baa",
}
W = 256


def read(site):
    archive = "ipblab" if site == "ipblab" else "2dslam"
    p = ROOT / (archive + ".zip")
    p.parent.mkdir(exist_ok=True, parents=True)
    if not p.exists():
        with urlopen(
            "https://www.ipb.uni-bonn.de/html/projects/kuang2023ral/" + p.name,
            timeout=90,
        ) as f:
            src = f.read()
        if hashlib.sha256(src).hexdigest() != HASH[archive]:
            raise ValueError(p)
        p.write_bytes(src)
    assert hashlib.sha256(p.read_bytes()).hexdigest() == HASH[archive]
    with zipfile.ZipFile(p) as f:
        if site == "ipblab":
            d = json.loads(f.read("ipblab/loc_test/test1/seq_1.json"))
            ext = np.loadtxt(io.BytesIO(f.read("ipblab/loc_test/b2l.txt")))
        else:
            d = json.loads(f.read(site + "/train.json"))
    records = d["scans"]
    ranges = np.array(
        [s["range_reading" if site == "ipblab" else "range_readings"] for s in records]
    )
    poses = np.array([s["pose_gt" if site == "ipblab" else "odom"] for s in records])
    assert ranges.shape == (len(poses), d["num_beams"]) and np.isfinite(poses).all()
    base = poses[:, :2].copy()
    if site == "ipblab":
        c, s = np.cos(poses[:, 2]), np.sin(poses[:, 2])
        u, v = ext[:2, 3]
        poses[:, 0] += c * u - s * v
        poses[:, 1] += s * u + c * v
        poses[:, 2] += np.arctan2(ext[1, 0], ext[0, 0])
    else:
        mats = np.array([s["transform_matrix"] for s in records])
        assert np.allclose(mats[:, :2, 2], base)
    return (
        base,
        poses,
        ranges,
        d["angle_min"] + np.arange(d["num_beams"]) * d["angle_res"],
    )


def frames(data, first, variant="main"):
    base, poses, ranges, angles = data
    origin = base[first + 7]
    grid = np.full(W * W, int(variant == "unknown"), np.uint8)
    for k in range(first, first + {"long": 64, "runtime": 32}.get(variant, 20)):
        x, y, a = poses[k]
        sx, sy = (np.array([x, y]) - origin) * 20 + 128
        distances = ranges[k]
        valid = np.isfinite(distances) & (distances > 0.05)
        theta = angles[valid] + a
        d = distances[valid]
        c, s = np.cos(theta), np.sin(theta)
        steps = np.arange(201)[:, None]
        u = np.rint(sx + steps * c).astype(int)
        v = np.rint(sy + steps * s).astype(int)
        inside = (
            (steps < np.minimum(d, 10) * 20) & (u >= 0) & (v >= 0) & (u < W) & (v < W)
        )
        grid[(v * W + u)[inside]] = 0
        u = np.rint(sx + d * 20 * c).astype(int)
        v = np.rint(sy + d * 20 * s).astype(int)
        hit = (d < 10) & (u >= 0) & (v >= 0) & (u < W) & (v < W)
        grid[(v * W + u)[hit]] = 1
        if k < first + 7:
            continue
        path = np.rint((base[first : k + 1] - origin) * 20 + 128).astype(int)
        inside = np.all((path >= 5) & (path < W - 5), axis=1)
        if not inside[-1]:
            break
        ds = ((path - path[-1]) ** 2).sum(1)
        ds[~inside] = -1
        goal = path[7] if variant == "home" else path[np.argmax(ds)]
        yield int(path[-1] @ [1, W]), int(goal @ [1, W]), grid.copy()


def prepare(site, variant="main"):
    data = read(site)
    n = len(data[0])
    assert n >= 240
    name = site if variant == "main" else site + "_" + variant
    p = ROOT / (name + ".bin")
    counts = []
    with p.open("wb") as f:
        starts = np.linspace(0, n - 20, 12, dtype=int)
        if variant == "long":
            assert (np.diff(starts) >= 84).all()
            starts = starts[:-1] + 20
        if variant == "runtime":
            offset = 20 if site == "intel" else 84
            assert site != "mit" and (np.diff(starts) >= offset + 32).all()
            starts = starts[:-1] + offset
        for first in starts:
            samples = list(frames(data, first, variant))
            counts.append(len(samples))
            f.write(np.array([first, len(samples)], "<u4").tobytes())
            for src, dst, grid in samples:
                f.write(np.array([src, dst], "<u4").tobytes())
                f.write(grid.tobytes())
    print(site, n, counts, hashlib.sha256(p.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    import sys

    for site in sys.argv[1:] or SITES:
        prepare(site)
