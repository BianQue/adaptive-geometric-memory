import gzip
import hashlib
import struct
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from scipy.ndimage import maximum_filter

from planner_audit import audit, snapshots
from planner_data import ROOT, frames, read
from planner_run import measure, save, summarize
from planner_runtime import replay

URL = "https://raw.githubusercontent.com/MRPT/mrpt/45f302f26b1717170e56de7b866d5e4e1fb95440/modules/mrpt_data/datasets/2006-01ENE-21-SENA_Telecom%20Faculty_one_loop_only.rawlog"
SHA = "23137dedc3d694976de922d2f7e8c9878d6036bd5ba5ed52ef8d1bc57372e49d"
MODES = ["simple", "flush", "retain", "history", "epoch", "push", "pull"]
SITES = ["sena", "reverse", "fr079_ext", "mit_ext", "ipblab_ext"]


def sena():
    ROOT.mkdir(parents=True, exist_ok=True)
    p = ROOT / "sena.rawlog"
    if not p.exists():
        with urlopen(URL, timeout=45) as f:
            d = f.read()
        if hashlib.sha256(d).hexdigest() != SHA:
            raise ValueError("Unexpected SENA source")
        p.write_bytes(d)
    d = p.read_bytes()
    assert hashlib.sha256(d).hexdigest() == SHA
    b = gzip.decompress(d)
    assert len(b) == 224 * 2218 + 2049
    pose = np.zeros((225, 3))
    sensor = pose.copy()
    ranges = np.zeros((225, 361))
    stamp = []
    for i in range(225):
        buf = b[i * 2218 : (i + 1) * 2218]
        assert (
            buf[1:15] == b"CSensoryFrame\x02"
            and buf[20:44] == b"CObservation2DRangeScan\x06"
        )
        angle, forward, limit = struct.unpack_from("<f?f", buf, 44)
        assert np.isclose(angle, np.pi) and forward and limit == 80
        assert buf[54:62] == b"CPose3D\x01" and buf[63:72] == b"CMatrixD\x00"
        assert struct.unpack_from("<II", buf, 72) == (4, 4) and struct.unpack_from(
            "<I", buf, 210
        ) == (361,)
        mat = np.frombuffer(buf, "<f8", 16, 80).reshape(4, 4)
        assert np.allclose(mat[:3, :3], np.eye(3)) and np.allclose(
            mat[:3, 3], [0.78, 0, 0.3]
        )
        v = np.frombuffer(buf, "u1", 361, 1658)
        assert v.max() <= 1
        ranges[i] = np.where(v, np.frombuffer(buf, "<f4", 361, 214), np.nan)
        stamp.append(struct.unpack_from("<Q", buf, 2023)[0])
        x, y, a = pose[i]
        c, s = np.cos(a), np.sin(a)
        sensor[i] = x + c * mat[0, 3], y + s * mat[0, 3], a
        if i < 224:
            assert (
                buf[2073:2100] == b"CActionRobotMovement2D\x06" + bytes(4)
                and buf[2101:2109] == b"CPose2D\x01"
            )
            u, w, h = struct.unpack_from("<3d", buf, 2109)
            pose[i + 1] = x + c * u - s * w, y + s * u + c * w, a + h
    assert np.all(np.diff(stamp) > 0) and np.isfinite(pose).all()
    return pose[:, :2], sensor, ranges, np.linspace(-angle / 2, angle / 2, 361)


def prepare(site):
    if site in ("sena", "reverse"):
        data = sena()
        if site == "reverse":
            data = (*(a[::-1] for a in data[:3]), data[3])
        starts = range(0, 220, 20)
    else:
        data = read(site.split("_")[0])
        starts = np.linspace(0, len(data[0]) - 20, 12, dtype=int)[:-1]
    with (ROOT / (site + ".bin")).open("wb") as f:
        for i in starts:
            a = list(frames(data, i))
            f.write(struct.pack("<II", i, len(a)))
            for x, y, z in a:
                f.write(struct.pack("<II", x, y))
                f.write(z.tobytes())


def run(out, reps=7):
    out.mkdir(parents=True, exist_ok=True)
    for s in SITES:
        prepare(s)
    rows = measure(out, reps, SITES, "external")
    summarize(rows, out, 11)
    actions = []
    epochs = []
    schedules = []
    for s in SITES:
        a, _ = audit(s)
        epochs.extend(a)
        for first, seq in snapshots(s):
            for alg in ("astar", "dijkstra"):
                items, choices = replay(s, first, seq, alg, MODES)
                actions.extend(items)
                schedules.extend(choices)
                maps = [r for r in a if r["first"] == first and r["planner"] == alg]
                events = np.fromfile(ROOT / f"{s}_{first}_{alg}.trace", "<u4")
                last = 0
                live = np.zeros(2048, bool)
                old = np.zeros((256, 256), np.uint8)
                for i, end in enumerate(np.flatnonzero(events == 2**32 - 1)):
                    z = seq[i][-1]
                    dirty = (
                        maximum_filter(z != old, size=9, mode="constant")
                        .reshape(-1, 32)
                        .any(1)
                    )
                    old = z
                    live[dirty] = False
                    targets = np.unique((events[last:end] & 65535) // 32)
                    last = end + 1
                    expected = {
                        "epoch": maps[i]["reset"],
                        "push": maps[i]["keep"],
                        "pull": int((~live[targets]).sum()),
                    }
                    live[targets] = True
                    x = {
                        r["mode"]: int(r["builds"])
                        for r in items
                        if int(r["epoch"]) == i and r["mode"] in expected
                    }
                    assert x == expected and x["push"] <= x["pull"] <= x["epoch"]
                for m in MODES:
                    g = [
                        r
                        for r in rows
                        if r["site"] == s
                        and int(r["first"]) == first
                        and r["mode"] == m
                        and r["planner"] == alg
                    ]
                    assert len(g) == reps and {int(r["build"]) for r in g} == {
                        sum(int(r["builds"]) for r in items if r["mode"] == m)
                    }
    save(out / "epochs.csv", epochs)
    save(out / "actions.csv", actions)
    save(out / "schedules.csv", schedules)
    for r in (out / "summary.csv").read_text().splitlines():
        if ",astar," in r:
            print(r)


if __name__ == "__main__":
    run(Path("rerun/planner/external"))
