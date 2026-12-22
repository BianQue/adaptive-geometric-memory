import csv
from collections import defaultdict
from pathlib import Path

from scipy.stats import rankdata

from robot_analysis import auc, summary, write


def read(path):
    with path.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def audit(out):
    ids = {}
    first = defaultdict(list)
    fingerprints = {}
    for split in ["train", "validation", "test"]:
        for r in read(out / f"hsr_{split}.csv"):
            name = r["id"]
            assert name not in ids
            ids[name] = split
            first[r["sha256"]].append(name)
        for r in read(out / f"hsr_hash_{split}.csv"):
            assert ids[r["id"]] == split
            fingerprints[r["id"]] = r
    pairs = [sorted(v) for v in first.values() if len(v) > 1]
    assert len(ids) == len(fingerprints) == 121 and pairs == [
        ["trial_041", "trial_103"]
    ], pairs
    a, b = pairs[0]
    assert ids[a] == "train" and ids[b] == "test"
    checks = []
    for k in ["depth", "rgb", "rendered_body", "arrays", "wrench", "poses", "labels"]:
        streams = defaultdict(list)
        for name, r in fingerprints.items():
            streams[r[k]].append(name)
        same = sorted([sorted(v) for v in streams.values() if len(v) > 1])
        if k in ("depth", "wrench"):
            assert same == pairs, (k, same)
        checks.append(
            dict(
                train=a,
                test=b,
                stream=k,
                identical=int(fingerprints[a][k] == fingerprints[b][k]),
                unique=len(streams),
            )
        )
    print("overlap", checks, flush=True)
    write(out / "hsr_overlap.csv", checks)
    trials = [r for r in read(out / "hsr_test.csv") if r["id"] != b]
    for t, x, y in zip(
        trials,
        rankdata([float(r["force"]) for r in trials]),
        rankdata([float(r["visual"]) for r in trials]),
    ):
        t["fusion"] = (x + y) / 2
    scores = auc(
        trials, "anomaly", ["force", "torque", "length", "first30", "visual", "fusion"]
    )
    write(out / "hsr_unique_auc.csv", scores)
    rows = [r for r in read(out / "hsr_tiles.csv") if r["id"] != b]
    for r in rows:
        for k in ["reads", "n", "no_read", "logical_bytes"]:
            r[k] = int(r[k])
    summary(out, "hsr_unique", rows)
    print((out / "hsr_unique_auc.csv").read_text())


if __name__ == "__main__":
    audit(Path("robot_results"))
