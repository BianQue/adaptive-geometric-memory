import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from PIL import Image
from scipy.io import loadmat

from memory import build, decide, plan, tile_reader
from robot_sources import D
from scenes import oracle, probes

SEED = 4578539
METHODS = ("min4", "half", "adaptive", "point10", "point12", "zeros")


def write(p, rows):
    assert rows
    with p.open("w", newline="", encoding="utf8") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator=chr(10))
        w.writeheader()
        w.writerows(rows)


def interval(x):
    return [round(float(i), 6) for i in np.quantile(x, [0.025, 0.975])]


def score(v):
    if not np.isfinite(v).all() or len(v) < 30 or v.shape[1] != 6:
        raise ValueError("invalid wrench rows")
    dx = np.diff(v, axis=0)
    force = np.linalg.norm(dx[:, :3], axis=1)
    return dict(
        length=len(v),
        force=float(force.max()),
        torque=float(np.linalg.norm(dx[:, 3:], axis=1).max()),
        first30=float(force[:29].max()),
    )


def auc(rows, endpoint, features):
    y = np.array([int(r[endpoint]) for r in rows])
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    if not len(pos) or not len(neg):
        return []
    rng = np.random.default_rng(SEED)
    a = rng.multinomial(len(pos), np.full(len(pos), 1 / len(pos)), 10000) / len(pos)
    b = rng.multinomial(len(neg), np.full(len(neg), 1 / len(neg)), 10000) / len(neg)
    result = []
    dist = {}
    for name in features:
        v = np.array([float(r[name]) for r in rows])
        assert np.isfinite(v).all()
        diff = v[pos, None] - v[None, neg]
        W = (diff > 0) + 0.5 * (diff == 0)
        z = np.einsum("ij,ij->i", a @ W, b)
        dist[name] = (W.mean(), z)
    if "force" in dist:
        for other in ["length", "first30", "fusion"]:
            if other in dist:
                dist["force_minus_" + other] = (
                    dist["force"][0] - dist[other][0],
                    dist["force"][1] - dist[other][1],
                )
    for name, (value, z) in dist.items():
        lo, hi = interval(z)
        result.append(
            dict(
                target=endpoint,
                score=name,
                positive=len(pos),
                negative=len(neg),
                estimate=round(float(value), 6),
                low=lo,
                high=hi,
            )
        )
    return result


def cria(out):
    rows = []
    skipped = []
    for i in range(1, 151):
        p = D / f"episode_{i:06d}.parquet"
        if not p.exists():
            skipped.append(i)
            continue
        a = pq.read_table(p)

        def col(k):
            return np.asarray(a[k].to_pylist())

        assert (col("episode_index") == i).all() and np.array_equal(
            col("frame_index"), np.arange(len(a))
        )
        chunks = col("observation.state.wrench_raw_chunk").astype(float)
        n = col("observation.state.wrench_chunk_valid_len")
        assert ((n >= 0) & (n <= chunks.shape[1])).all()
        v = (
            chunks * (np.arange(chunks.shape[1])[None, :, None] < n[:, None, None])
        ).sum(1)[n > 0] / n[n > 0, None]
        label = col("episode_label")
        frame = col("frame_label")
        ts = col("timestamp_us")
        assert len(set(label)) == 1 and set(frame) <= {0, 1} and label[0] in (0, 1)
        rows.append(
            dict(
                id=i,
                failure=int(label[0] == 0),
                anomaly=int(0 in frame),
                first_anomaly=int(np.argmax(frame == 0)) if 0 in frame else -1,
                **score(v),
                frames=len(a),
                empty=int((n == 0).sum()),
                nonmonotone=int((np.diff(ts) <= 0).sum()),
                median_dt_us=int(np.median(np.diff(ts))),
                sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
            )
        )
    assert len(rows) >= 135, skipped
    assert len(set(r["sha256"] for r in rows)) == len(rows)
    write(out / "cria.csv", rows)
    features = ["force", "torque", "length", "first30"]
    results = auc(rows, "failure", features) + auc(rows, "anomaly", features)
    write(out / "cria_auc.csv", results)
    print(
        "CRIA",
        len(rows),
        "missing",
        skipped,
        "zero rows",
        sum(r["empty"] for r in rows),
        "clock violations",
        sum(r["nonmonotone"] for r in rows),
        "label counts",
        collections.Counter((r["failure"], r["anomaly"]) for r in rows),
        flush=True,
    )
    print((out / "cria_auc.csv").read_text())


def geometry(depth, name, group, questions=None):
    depth = depth[: depth.shape[0] // 16 * 16, : depth.shape[1] // 16 * 16]
    if questions is None:
        questions = [
            q for split in ("near", "far") for q in probes(depth, name, split, 128)
        ]
    targets = np.array([oracle(depth, q) for q in questions])
    clear = targets > np.array([q.reach for q in questions])
    masks = [
        ("all", np.ones(256, dtype=bool)),
        ("hole", targets == 0),
        ("observed_stop", (targets != 0) & ~clear),
        ("clear", clear),
    ]
    costs = {}
    rows = []
    for m in METHODS:
        index = build(depth, m)
        assert index.nbytes == depth.size // 32
        work = plan(questions, index, m)
        actual, n = zip(
            *(decide(q, w, tile_reader(depth)) for q, w in zip(questions, work))
        )
        assert np.array_equal(actual, clear), (name, m)

        def forbid(*args):
            raise AssertionError("zero budget touched a tile")

        for q, w, a, k in zip(questions, work, actual, n):
            assert decide(q, w, forbid, budget=0) == (a if k == 0 else None, 0)
        costs[m] = np.asarray(n)
        touched = np.array([w.indexed for w in work])
        assert all((not w.tiles) == (n[i] == 0) for i, w in enumerate(work))
        for j, split in enumerate(["near", "far"]):
            for label, mask in masks:
                use = mask & (np.arange(256) // 128 == j)
                k = costs[m][use]
                rows.append(
                    dict(
                        id=name,
                        group=group,
                        split=split,
                        stratum=label,
                        method=m,
                        n=len(k),
                        reads=k.sum(),
                        no_read=(k == 0).sum(),
                        logical_bytes=512 * k.sum() + 8 * touched[use].sum(),
                    )
                )
    assert (costs["zeros"] <= costs["adaptive"]).all() and (
        costs["adaptive"] <= costs["min4"]
    ).all()
    assert np.array_equal(costs["min4"][clear], costs["zeros"][clear])
    return rows


def summary(out, name, rows):
    write(out / (name + "_tiles.csv"), rows)
    results = []
    for split in ["near", "far"]:
        for section in ["all", "clear", "hole", "observed_stop"]:
            sub = [r for r in rows if r["split"] == split and r["stratum"] == section]
            means = {}
            counts = {}
            calc = {}
            for m in METHODS:
                s = [r for r in sub if r["method"] == m]
                groups = sorted(set(r["group"] for r in s))
                n = sum(r["n"] for r in s)
                if not n:
                    continue
                costs = np.array(
                    [sum(t["reads"] for t in s if t["group"] == g) for g in groups]
                )
                size = np.array(
                    [sum(t["n"] for t in s if t["group"] == g) for g in groups]
                )
                means[m] = costs
                counts[m] = size
                calc[m] = dict(
                    n=n,
                    reads=int(costs.sum()),
                    per_query=round(float(costs.sum() / n), 7),
                    no_read=sum(int(t["no_read"]) for t in s),
                    bytes=sum(int(t["logical_bytes"]) for t in s),
                )
            for m in means:
                ref = {"adaptive": "min4", "zeros": "point10"}.get(m, "min4")
                delta = means[m] - means[ref]
                size = counts[m]
                rng = np.random.default_rng(SEED)
                pick = rng.integers(0, len(groups), (10000, len(groups)))
                denominators = size[pick].sum(1)
                ok = denominators > 0
                lo, hi = (
                    interval(delta[pick].sum(1)[ok] / denominators[ok])
                    if len(groups) > 1
                    else ("", "")
                )
                results.append(
                    dict(
                        split=split,
                        stratum=section,
                        method=m,
                        **calc[m],
                        ref=ref,
                        delta=round(float(delta.sum() / size.sum()), 7),
                        low=lo,
                        high=hi,
                        groups=int((size > 0).sum()),
                    )
                )
    write(out / (name + "_summary.csv"), results)
    print(
        name,
        "frames",
        len(set(r["id"] for r in rows)),
        [
            (r["split"], r["method"], r["reads"], r["low"], r["high"])
            for r in results
            if r["stratum"] == "all"
        ],
    )


def graspnet(out):
    src = "https://raw.githubusercontent.com/graspnet/graspnet-baseline/main/doc/example_data/"
    from robot_sources import get_file

    for name, expected in [
        (
            "depth.png",
            "1364d7aad87fed2c8e21bf177b6074d7b72bb16b61dd332eb47f93dce5b823c7",
        ),
        (
            "meta.mat",
            "9ed5451d1f3b34c2f78f9912e16c004b416a20fce22f950fdfc0a1245d06c5d4",
        ),
    ]:
        p = get_file(name, src + name, b"")
        assert hashlib.sha256(p.read_bytes()).hexdigest() == expected
    info = loadmat(D / "meta.mat")
    assert (
        info["intrinsic_matrix"].shape == (3, 3) and info["factor_depth"].item() == 1000
    )
    depth = np.asarray(Image.open(D / "depth.png"))
    assert depth.shape == (720, 1280)
    summary(out, "grasp", geometry(depth, "grasp_demo", "demo"))


def metric_depth(v):
    return (
        np.where(np.isfinite(v) & (v > 0), np.rint(v * 1000), 0)
        .clip(0, 32767)
        .astype(np.uint16)
    )


def ur(out):
    files = sorted((D / "ur").rglob("trial_results.json"))
    assert len(files) == 96, len(files)
    trials = []
    measures = []
    for p in files:
        obs = json.loads(p.read_bytes())
        events = [
            json.loads(x)
            for x in p.with_name("trial_events.jsonl").read_text().splitlines()
        ]
        trial = p.parent.parent.name
        obj = obs["object_id"]
        m = obs["method"]
        mode = p.parent.parent.parent.name
        depth_file = next((p.parent / "estimation_scene").glob("*/depth_m.npy"))
        v = np.load(depth_file, allow_pickle=False)
        assert v.shape == (720, 1280) and v.dtype == np.float32
        z = metric_depth(v)
        record = list(csv.DictReader((p.parent.parent / "results.csv").open()))
        assert record
        for field in (
            "placement_success",
            "grasp_final_success",
            "failure_reason",
            "method",
            "object_id",
            "pose_success",
        ):
            assert all(
                row[field] == ("" if obs[field] is None else str(obs[field]))
                for row in record
            )
        cfg = json.loads(p.with_name("trial_config.json").read_bytes())
        assert cfg["object_id"] == obj and cfg["method"] == m and mode in ("4D", "6D")
        assert any(e["event"] == "pose_estimation_completed" for e in events)
        measures.extend(geometry(z, trial, obj))
        trials.append(
            dict(
                id=trial,
                object=obj,
                method=m,
                mode=mode,
                gmcnet=int(m == "gmcnet"),
                holes=float(np.mean(z == 0)),
                pose=int(obs["pose_success"]),
                grasp_recorded=int(obs["grasp_final_success"] is not None),
                failure=int(obs["placement_success"] is not True),
                grasp_failure=int(obs["grasp_final_success"] is False),
                csv_rows=len(record),
                reason=obs["failure_reason"] or "",
                events=len(events),
                nonmonotone=sum(
                    a["time"] > b["time"] for a, b in zip(events, events[1:])
                ),
                sha256=hashlib.sha256(depth_file.read_bytes()).hexdigest(),
            )
        )
    assert len(set(t["id"] for t in trials)) == 96
    write(out / "ur.csv", trials)
    summary(out, "ur", measures)
    exe = [t for t in trials if t["grasp_recorded"]]
    write(
        out / "ur_auc.csv",
        [
            dict(population=group, **r)
            for group, subset, endpoint in [
                ("all", trials, "failure"),
                ("executed", exe, "failure"),
                ("executed", exe, "grasp_failure"),
            ]
            for r in auc(subset, endpoint, ["holes", "gmcnet"])
        ],
    )
    print(
        "UR",
        collections.Counter((r["method"], r["failure"], r["reason"]) for r in trials),
    )
    print((out / "ur_auc.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Do not disable assertions")
    arg = argparse.ArgumentParser()
    arg.add_argument("--out", type=Path, default=Path("robot_results"))
    arg.add_argument("arms", nargs="+", choices=["ur", "cria", "graspnet"])
    opt = arg.parse_args()
    opt.out.mkdir(parents=True, exist_ok=True)
    for arm in opt.arms:
        {"ur": ur, "cria": cria, "graspnet": graspnet}[arm](opt.out)
