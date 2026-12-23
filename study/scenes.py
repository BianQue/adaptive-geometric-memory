from pathlib import Path
from dataclasses import dataclass
from hashlib import sha256
import numpy as np
import py7zr
from acquire import ROOT, SCENES


@dataclass(frozen=True)
class Query:
    y: int
    x: int
    radius: int
    reach: int


def oracle(depth, q):
    y, x, r = q.y, q.x, q.radius
    yy, xx = np.ogrid[-r:r+1, -r:r+1]
    patch = depth[y-r:y+r+1, x-r:x+r+1]
    return int(patch[yy**2 + xx**2 <= r*r].min())


def seed(name):
    return int.from_bytes(sha256(name.encode()).digest()[:8], "little")


def prepare():
    for suffix in ("", "_gt"):
        with py7zr.SevenZipFile(ROOT / f"two_view_training{suffix}.7z") as archive:
            archive.extractall(ROOT / "eth")
    assert len(list((ROOT / "eth").glob("*/disp0GT.pfm"))) == 27


def files():
    return [ROOT / "MB" / s / "disp0.pfm" for s in SCENES] + sorted((ROOT / "eth").glob("*/disp0GT.pfm"))


def load(path):
    params = dict(line.split("=", 1) for line in path.with_name("calib.txt").read_text().splitlines() if "=" in line)
    f = float(params["cam0"][1:].split()[0])
    with path.open("rb") as src:
        assert src.readline().strip() == b"Pf"
        w, h = map(int, src.readline().split())
        assert (w, h) == (int(params["width"]), int(params["height"]))
        dtype = "<f4" if float(src.readline()) < 0 else ">f4"
        disparity = np.fromfile(src, dtype).reshape(h, w)[::-1].astype(float)
    v = disparity + float(params["doffs"])
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(np.isfinite(disparity) & (v > 0), f * float(params["baseline"]) / v, 0)
    return np.floor(z[:h//16*16, :w//16*16].clip(0, 32767)).astype(np.uint16)


def probes(depth, name, split, size=512):
    rng = np.random.default_rng(seed(name + ":" + split))
    radii = rng.permutation(np.resize([5, 11, 23, 47], size))
    sign = rng.permutation(np.resize([-1, 1], size))
    for i, r in enumerate(radii):
        y, x = (int(rng.integers(r, n-r)) for n in depth.shape)
        if split == "near":
            d = int(depth[y, x]) or 2000
            z = d * (1 + sign[i]*rng.uniform(.005, .12))
        else:
            z = np.exp(rng.uniform(np.log(400), np.log(8000)))
        yield Query(y, x, int(r), min(32766, max(1, int(z))))


if __name__ == "__main__":
    prepare()
    for p in (files()[0], files()[-1]):
        z = load(p)
        q = list(probes(z, p.parent.name, "near"))
        print(p, z.shape, np.quantile(z, [0, .5, 1]), "clear", sum(oracle(z, a) > a.reach for a in q), len(q))
