import json
from pathlib import Path

import numpy as np
from PIL import Image

from memory import XX, YY, bounds, build, decide, distance, plan, tile_reader
from robot_analysis import SEED, D, interval, metric_depth, write
from robot_masks import generated
from scenes import probes


def joins(z, queries):
    y, x, r, t = np.array([(q.y, q.x, q.radius, q.reach) for q in queries]).T
    n = 1 + (r.max() + 15) // 16
    dy, dx = np.mgrid[-n : n + 1, -n : n + 1].reshape(2, -1)
    iy = y[:, None] // 16 + dy
    ix = x[:, None] // 16 + dx
    d = distance(16 * iy - y[:, None], 16 * ix - x[:, None], 16, 16)
    j, k = np.where(d <= r[:, None] ** 2)
    ty = iy[j, k]
    tx = ix[j, k]
    a = 16 * ty[:, None] - y[j, None]
    b = 16 * tx[:, None] - x[j, None]
    gy, gx = np.mgrid[0:16:8, 0:16:8].reshape(2, -1)
    cells = distance(a + gy, b + gx, 8, 8) <= r[j, None] ** 2
    patch = z[16 * ty[:, None] + YY.ravel(), 16 * tx[:, None] + XX.ravel()]
    inside = (a + YY.ravel()) ** 2 + (b + XX.ravel()) ** 2 <= r[j, None] ** 2
    true = np.where(inside, patch, 32768).min(1)
    depth = np.where(z[y, x] == 0, 2000, z[y, x]).astype(float)

    def cdf(k):
        v = k / depth[j]
        near = 0.5 * (
            np.clip((v - 0.88) / 0.115, 0, 1) + np.clip((v - 1.005) / 0.115, 0, 1)
        )
        far = np.clip(np.log(np.maximum(1, k) / 400) / np.log(20), 0, 1)
        return np.where(
            k[:, None] <= 1,
            0,
            np.where(k[:, None] >= 32767, 1, np.stack((near, far), axis=1)),
        )

    result = {}
    indices = {name: build(z, name) for name in ("point10", "zeros")}
    exact = bounds(indices["zeros"][ty, tx], "zeros")
    quantized = bounds(indices["point10"][ty, tx], "point10")
    for m, fields in [
        ("zeros", exact),
        ("point10", quantized),
        ("ideal", exact[:2] + quantized[2:]),
    ]:
        low, high, wy, wx, h, w = fields
        risk = np.where(cells, low, 32768).min(1)
        hit = distance(a + wy, b + wx, h, w, True) <= r[j, None] ** 2
        cert = np.full(len(y), 32768)
        np.minimum.at(cert, j, np.where(hit, high, 32768).min(1))
        order = np.lexsort((d[j, k], risk, j))
        # A large per-query offset resets the prefix minimum at every new disc.
        offset = (len(y) - j) * 65536
        inclusive = np.minimum.accumulate((true + offset)[order]) - offset
        prior = np.where(np.diff(j, prepend=-1) != 0, 32768, np.roll(inclusive, 1))
        end = np.minimum(prior, cert[j])
        start = risk[order]
        mass = (cdf(end) - cdf(start)).clip(0, 1)
        result[m] = mass.sum(0) / len(y)
        if m != "ideal":
            observed = np.bincount(j[(start <= t[j]) & (t[j] < end)], minlength=len(y))
            brute = [
                decide(q, p, tile_reader(z))[1]
                for q, p in zip(queries, plan(queries, indices[m], m))
            ]
            assert np.array_equal(observed, brute)
    assert (result["zeros"] + 1e-12 >= result["ideal"]).all()
    return result


def evaluate(z, name, group, workload, mask=None):
    questions = list(
        probes(z, name, "near", 128)
        if mask is None
        else generated(z, mask, name, "near")
    )
    costs = joins(z, questions)
    return [
        dict(
            workload=workload,
            id=name,
            group=group,
            law=law,
            **{k: float(x[i]) for k, x in costs.items()},
        )
        for i, law in enumerate(["near", "far"])
    ]


def collect(out, rows):
    write(out / "reach_integral.csv", rows)
    results = []
    mixtures = []
    for w in sorted(set(t["workload"] for t in rows)):
        contrast = []
        for law in ["near", "far"]:
            s = [t for t in rows if t["workload"] == w and t["law"] == law]
            g = sorted(set(t["group"] for t in s))
            a = np.array(
                [
                    [
                        np.mean([t[k] for t in s if t["group"] == b])
                        for k in ("zeros", "point10", "ideal")
                    ]
                    for b in g
                ]
            )
            diff = a[:, 0] - a[:, 1]
            contrast.append(diff)
            picks = np.random.default_rng(SEED).integers(len(g), size=(10000, len(g)))
            lo, hi = interval(diff[picks].mean(1))
            z, p, i = a.mean(0)
            results.append(
                dict(
                    workload=w,
                    law=law,
                    groups=len(g),
                    zeros=z,
                    point10=p,
                    ideal=i,
                    location_cost=z - i,
                    depth_cost=p - i,
                    delta=z - p,
                    low=lo,
                    high=hi,
                    negative=int((diff < 0).sum()),
                )
            )
        near, far = contrast
        if near.mean() * far.mean() < 0:
            a, b = near[picks].mean(1), far[picks].mean(1)
            ok = a * b < 0
            lo, hi = interval(b[ok] / (b[ok] - a[ok]))
            mixtures.append(
                dict(
                    workload=w,
                    threshold=far.mean() / (far.mean() - near.mean()),
                    low=lo,
                    high=hi,
                    interior_draws=int(ok.sum()),
                )
            )
    write(out / "reach_mixture.csv", mixtures)
    write(out / "reach_summary.csv", results)
    print((out / "reach_summary.csv").read_text())


def ur_integral():
    rows = []
    for p in sorted((D / "ur").rglob("trial_results.json")):
        name = p.parent.parent.name
        obj = json.loads(p.read_bytes())["object_id"]
        f = next((p.parent / "estimation_scene").glob("*/depth_m.npy"))
        z = metric_depth(np.load(f, allow_pickle=False))
        mask = np.asarray(Image.open(f.with_name("selected_mask_eroded.png")))
        rows.extend(evaluate(z, name, obj, "uniform"))
        rows.extend(evaluate(z, name, obj, "mask", mask))
    return rows


if __name__ == "__main__":
    collect(Path("rerun"), ur_integral())
