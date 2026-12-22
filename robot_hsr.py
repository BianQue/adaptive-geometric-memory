import argparse
import collections
import hashlib
import io
import json
import tarfile
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from robot_analysis import D, auc, geometry, score, summary, write
from robot_fetch import getmeta


def parse(split, out):
    file = next(
        f for f in getmeta()["files"] if f["key"] == "place_action_" + split + ".tar.gz"
    )
    archive = D / file["key"]
    with archive.open("rb") as stream:
        if (
            archive.stat().st_size != file["size"]
            or "md5:" + hashlib.file_digest(stream, "md5").hexdigest()
            != file["checksum"]
        ):
            raise ValueError("archive checksum")
    trials = collections.defaultdict(dict)
    other = collections.Counter()
    with tarfile.open(archive, "r|gz") as tar:
        for item in tar:
            if not item.isfile():
                continue
            parts = item.name.split("/")
            if len(parts) < 3 or not parts[1].startswith("trial_"):
                other[item.name] += 1
                continue
            name, kind = parts[1:3]
            t = trials[name]
            if (
                kind in ("depth", "rgb", "rendered_body")
                or kind.endswith(".npy")
                or kind == "annotation.json"
            ):
                key = "/".join(parts[2:])
                raw = tar.extractfile(item).read()
                digests = t.setdefault("digests", {})
                if key in digests:
                    raise ValueError("duplicate member")
                digests[key] = hashlib.sha256(raw).hexdigest()
            if kind == "depth":
                i = int(Path(parts[-1]).stem.split("_")[-1])
                buf = raw
                z = np.load(io.BytesIO(buf), allow_pickle=False)
                assert z.shape == (480, 640) and z.dtype == np.uint16
                if "first" not in t or i < t["first"]:
                    t["first"] = i
                    t["map"] = z.copy()
                    t["hash"] = hashlib.sha256(buf).hexdigest()
                frames = t.setdefault("frames", {})
                if i in frames:
                    raise ValueError("duplicate frame")
                frames[i] = z[::8, ::8].copy() != 0
            elif kind == "annotation.json":
                t["labels"] = json.loads(raw)
            elif kind.endswith(".npy"):
                t[kind] = np.load(io.BytesIO(raw), allow_pickle=False)
            elif kind in ("rgb", "rendered_body"):
                i = int(Path(parts[-1]).stem.split("_")[-1])
                t.setdefault(kind, set()).add(i)
            else:
                other[kind] += 1
    print(
        split,
        len(trials),
        "other fields",
        other.most_common(10),
        "arrays",
        sorted(set(k for t in trials.values() for k in t)),
        flush=True,
    )
    assert len(trials) == dict(train=48, validation=6, test=67)[split]
    print(
        "labels",
        collections.Counter(
            str(t["labels"].get("Outcomes")) for t in trials.values()
        ).most_common(20),
        str(next(iter(trials.values()))["labels"])[:350],
        flush=True,
    )
    fingerprints = []
    rows = []
    all_geo = []
    integral = []
    sensitivity = []
    for name, t in sorted(trials.items()):
        indexes = sorted(t["frames"])
        v = np.stack([t["frames"][i] for i in indexes])
        w = t["wrench.npy"]
        poses = t["camera_matrix.npy"]
        camera_ok = np.isfinite(poses).all() and poses.shape[1:] == (4, 4)
        assert camera_ok and np.allclose(poses[:, 3], [0, 0, 0, 1])
        assert t["rgb"] == t["rendered_body"] == set(indexes)
        assert len(poses) == len(w) == len(indexes)
        files = t["digests"]
        streams = {}
        for group in (
            "depth",
            "rgb",
            "rendered_body",
            "arrays",
            "wrench",
            "poses",
            "labels",
        ):
            subset = [
                (k, v)
                for k, v in sorted(files.items())
                if k.startswith(group + "/")
                or (group == "arrays" and "/" not in k and k.endswith(".npy"))
                or (group == "wrench" and k == "wrench.npy")
                or (group == "poses" and k == "camera_matrix.npy")
                or (group == "labels" and k == "annotation.json")
            ]
            assert subset
            streams[group] = hashlib.sha256(json.dumps(subset).encode()).hexdigest()
        fingerprints.append(dict(id=name, n=len(files), **streams))
        labels = t["labels"]["Outcomes"]
        assert isinstance(labels, list) and labels
        label = "|".join(str(x) for x in labels)
        rows.append(
            dict(
                id=name,
                outcome=label,
                annotation_keys="|".join(sorted(t["labels"])),
                anomaly=int(labels != ["Success"]),
                **score(w),
                visual=float((v[1:] != v[:-1]).mean(axis=(1, 2)).max()),
                first_frame=indexes[0],
                last_frame=indexes[-1],
                depth_frames=len(indexes),
                frame_gaps=int((np.diff(indexes) != 1).sum()),
                poses=len(poses),
                camera_ok=int(camera_ok),
                holes=float((t["map"] == 0).mean()),
                sha256=t["hash"],
            )
        )
        if split == "test":
            from robot_integral import evaluate
            from robot_sensitivity import audit

            grid = np.minimum(t["map"], 32767)
            all_geo.extend(geometry(grid, name, name))
            integral.extend(evaluate(grid, name, name, "hsr"))
            sensitivity.extend(audit(grid, name, name))
    for r, fx, vx in zip(
        rows,
        rankdata([r["force"] for r in rows]),
        rankdata([r["visual"] for r in rows]),
    ):
        r["fusion"] = (fx + vx) / 2
    print(
        split,
        "units",
        len(rows),
        "anomalies",
        sum(r["anomaly"] for r in rows),
        "frame matches",
        sum(r["poses"] == r["length"] == r["depth_frames"] for r in rows),
        "unique first",
        len(set(r["sha256"] for r in rows)),
        flush=True,
    )
    assert len(set(r["sha256"] for r in rows)) == len(rows)
    write(out / ("hsr_" + split + ".csv"), rows)
    write(out / f"hsr_hash_{split}.csv", fingerprints)
    if split == "test":
        from robot_sensitivity import aggregate

        aggregate(out, sensitivity, "hsr_")
        write(out / "hsr_integral.csv", integral)
        summary(out, "hsr", all_geo)
        results = auc(
            rows,
            "anomaly",
            ["force", "torque", "length", "first30", "visual", "fusion"],
        )
        normal = [r for r in rows if not r["anomaly"]]
        breakdown = []
        for label in sorted(set(t["outcome"] for t in rows if t["anomaly"])):
            sub = [r for r in rows if r["outcome"] == label] + normal
            for row in auc(
                sub, "anomaly", ["force", "torque", "visual", "length", "fusion"]
            ):
                breakdown.append(dict(outcome=label, **row))
        write(out / "hsr_strata.csv", breakdown)
        write(out / "hsr_auc.csv", results)
        print((out / "hsr_auc.csv").read_text())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["validation", "train", "test"])
    parser.add_argument("--out", type=Path, default=Path("robot_results"))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    parse(args.split, args.out)
