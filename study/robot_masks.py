import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from robot_analysis import D, geometry, metric_depth, summary, write
from scenes import Query, seed


def generated(z, mask, name, split):
    rng = np.random.default_rng(seed("mask:" + name + ":" + split))
    radii = rng.permutation(np.resize([5, 11, 23, 47], 128))
    sign = rng.permutation(np.resize([-1, 1], 128))
    iy, ix = np.nonzero(mask)
    h, w = z.shape
    valid = {
        r: np.flatnonzero((iy >= r) & (ix >= r) & (iy < h - r) & (ix < w - r))
        for r in set(radii)
    }
    for i, r in enumerate(radii):
        j = rng.choice(valid[r])
        y, x = int(iy[j]), int(ix[j])
        if split == "near":
            t = (int(z[y, x]) or 2000) * (1 + sign[i] * rng.uniform(0.005, 0.12))
        else:
            t = np.exp(rng.uniform(np.log(400), np.log(8000)))
        yield Query(y, x, int(r), min(32766, max(1, int(t))))


def run(out):
    logs = []
    rows = []
    for p in sorted((D / "ur").rglob("trial_results.json")):
        name = p.parent.parent.name
        obj = json.loads(p.read_bytes())["object_id"]
        f = next((p.parent / "estimation_scene").glob("*/depth_m.npy"))
        z = metric_depth(np.load(f, allow_pickle=False))
        m = f.with_name("selected_mask_eroded.png")
        mask = np.asarray(Image.open(m))
        assert mask.shape == z.shape and set(np.unique(mask)) == {0, 255}
        questions = [
            q for split in ("near", "far") for q in generated(z, mask, name, split)
        ]
        assert all(mask[q.y, q.x] for q in questions)
        rows.extend(geometry(z, name, obj, questions))
        logs.append(
            dict(
                id=name,
                object=obj,
                pixels=int(np.count_nonzero(mask)),
                holes=int(np.count_nonzero((mask > 0) & (z == 0))),
                sha256=hashlib.sha256(m.read_bytes()).hexdigest(),
            )
        )
    assert len(logs) == 96
    write(out / "mask_inputs.csv", logs)
    summary(out, "mask", rows)


if __name__ == "__main__":
    run(Path("robot_results"))
