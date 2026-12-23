import argparse
import hashlib
import io
import re
import tarfile
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from memory import cells, tile_reader
from scenes import Query, oracle
from workload import LIMIT, pack, quantiles, query, trace
from workload_data import ROOT, WASHINGTON, load
from workload_run import write


def objects(scene):
    with tarfile.open(ROOT / (scene + ".tar")) as arc:
        data = arc.extractfile(
            next(n for n in arc.getnames() if n.endswith(".mat"))
        ).read()
    boxes = loadmat(io.BytesIO(data))["bboxes"].ravel()
    frames = list(load(scene))
    rows = []
    for i in range(16):
        old, target = frames[i * 2 : i * 2 + 2]
        j, k = [int(re.search(r"_(\d+)_depth", v[0])[1]) for v in (old, target)]
        assert k == j + 1 and 1 <= j < len(boxes)
        annotations = boxes[j - 1].ravel()
        qs = []
        for obj in annotations:
            a, b, l, r = [
                int(obj[f].item()) - 1 for f in ["top", "bottom", "left", "right"]
            ]
            assert 0 <= a <= b < 480 and 0 <= l <= r < 640
            y, x = (a + b) // 2, (l + r) // 2
            d = int(old[-1][y, x])
            if d < 2:
                continue
            qs.append(Query(y, x, min(b - a, r - l) // 2, d - 1))
        row = {
            "scene": scene,
            "frame": j,
            "annotations": len(annotations),
            "n": len(qs),
            "mat_hash": hashlib.sha256(data).hexdigest(),
        }
        z = target[-1]
        if not qs:
            rows.append(
                {
                    **row,
                    **dict.fromkeys(
                        [
                            "stops",
                            "square_pixels",
                            "direct",
                            "cell6",
                            "cell8",
                            "ideal",
                            "support",
                            "cuts",
                            "index_visits",
                        ],
                        0,
                    ),
                }
            )
            continue
        truth = [oracle(z, q) <= q.reach for q in qs]
        w = trace(z, qs)
        row["stops"] = sum(truth)
        row["square_pixels"] = sum((q.radius * 2 + 1) ** 2 for q in qs)
        row["direct"] = sum(
            np.count_nonzero(
                (np.mgrid[-q.radius : q.radius + 1, -q.radius : q.radius + 1] ** 2).sum(
                    0
                )
                <= q.radius**2
            )
            for q in qs
        )
        m = cells(z, 8, 8).min(-1)
        for name, bits, bins in [("cell6", 4, 64), ("cell8", 2, 256)]:
            e = quantiles(m, bins)
            cnt, ans, visits = query(pack(z, e, bits), e, qs, tile_reader(z), bits=bits)
            assert np.array_equal(ans, truth)
            row[name] = cnt.sum()
        row["ideal"] = w.reads(np.arange(LIMIT + 1)).sum()
        cuts = np.unique([q.reach + 1 for q in qs])
        e = np.r_[0, cuts, LIMIT].astype(np.uint16)
        cnt, ans, visits = query(pack(z, e), e, qs, tile_reader(z))
        assert np.array_equal(ans, truth) and np.array_equal(
            cnt, w.reads(np.arange(LIMIT + 1))
        )
        row["support"] = cnt.sum()
        row["cuts"] = len(cuts)
        row["index_visits"] = visits
        rows.append(row)
    return rows


def run(out):
    rows = [row for scene in WASHINGTON for row in objects(scene)]
    out.mkdir(exist_ok=True, parents=True)
    path = out / "annotations.csv"
    write(path, rows)
    reference = Path("workload_results") / path.name
    if reference.resolve() != path.resolve():
        assert reference.read_bytes() == path.read_bytes()
    print(
        {
            k: int(sum(r[k] for r in rows))
            for k in rows[0]
            if k not in ["scene", "frame", "mat_hash"]
        },
        "max cuts",
        max(r["cuts"] for r in rows),
        "nonempty",
        sum(r["n"] > 0 for r in rows),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("rerun/workload"))
    run(p.parse_args().out)
