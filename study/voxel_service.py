"""V32. One continuous map, two rebuilds and a matched remote-work intervention."""

import csv
import ctypes as ct
import json
import platform
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import scipy
from scipy.ndimage import binary_dilation, convolve

from depth_stream import TUM, read_movie
from planner_run import save

SHAPE = (80, 60, 64)
BALL = np.square(np.indices((5, 5, 5)) - 2).sum(0) <= 4
MODES = ("incremental", "paired", "local", "dense")
START = (40, 30, 12)


def native(out):
    dll = out.resolve() / ("delta.dll" if sys.platform == "win32" else "libdelta.so")
    subprocess.run(
        ["rustc", "-O", "--crate-type=cdylib", "voxel_delta.rs", "-o", str(dll)],
        check=True,
    )
    lib = ct.CDLL(str(dll))
    plane = np.ctypeslib.ndpointer(np.uint8, 3, SHAPE, "C_CONTIGUOUS")
    lib.project.argtypes = [
        np.ctypeslib.ndpointer(np.uint16, 2, (480, 640), "C_CONTIGUOUS"),
        plane,
    ]
    lib.project.restype = None
    lib.revise.argtypes = [
        plane,
        plane,
        np.ctypeslib.ndpointer(np.int16, 3, SHAPE, "C_CONTIGUOUS"),
    ]
    lib.revise.restype = ct.c_uint32
    return lib


def roi(p, h):
    return tuple(
        slice(max(0, v - h), min(n, v + h + 1)) for n, v in zip(SHAPE, p, strict=True)
    )


def project(lib, z):
    a = np.empty(SHAPE, np.uint8)
    lib.project(z, a)
    return a


def number(p):
    return (int(p[0]) * 60 + int(p[1])) * 64 + int(p[2])


def propose(blocked, p, target):
    q = roi(p, 1)
    free = np.argwhere(~blocked)
    if not len(free):
        return p
    free += [s.start for s in q]
    return tuple(map(int, free[np.square(free - target).sum(1).argmin()]))


def decision(lib, mode, z, p, target, old):
    a = project(lib, z)
    q = roi(p, 1)
    count = None
    edits = -1
    if mode in ("incremental", "paired"):
        prev, base = old
        count = base.copy()
        edits = lib.revise(prev, a, count)
        blocked = count[q] > 0
    elif mode == "local":
        h = roi(p, 3)
        inner = tuple(
            slice(v.start - w.start, v.stop - w.start)
            for v, w in zip(q, h, strict=True)
        )
        blocked = binary_dilation(a[h], BALL)[inner]
    else:
        blocked = binary_dilation(a, BALL)[q]
    return propose(blocked, p, target), blocked, a, count, edits


def support(a):
    return convolve(a, BALL, output=np.int16, mode="constant")


def measure(out):
    out.mkdir(exist_ok=False, parents=True)
    build = Path("rerun") / out.name
    build.mkdir(parents=True, exist_ok=True)
    lib = native(build)
    rng = np.random.default_rng(32177)
    info = {
        "host": platform.platform(),
        "cpu": platform.processor(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "rust": subprocess.check_output(["rustc", "-V"], text=True).strip(),
        "revision": subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
        ).stdout.strip(),
    }
    (out / "host.json").write_text(json.dumps(info, indent=2))
    manifest = []
    rows = []
    for name in TUM:
        z, time, meta = read_movie(name, 640)
        assert len(z) == 640
        manifest.extend(meta[320:])
        for rep in range(3):
            pos = dict.fromkeys(MODES, START)
            prev = project(lib, z[320])
            base = support(prev)
            for t in range(321, 639):
                target = (60, 40, 44) if ((t - 321) // 80) % 2 == 0 else (20, 20, 44)
                budget = (time[t + 1] - time[t]) * 1000
                assert budget > 0
                current = project(lib, z[t])
                h = roi(pos["incremental"], 3)
                matched = current.copy()
                matched[h] = prev[h]
                local = int(np.count_nonzero(matched != current))
                remote = int(np.count_nonzero(matched != prev))
                previous = {
                    "incremental": (prev, base),
                    "paired": (matched, support(matched)),
                }
                pos["paired"] = pos["incremental"]
                results = {}
                for order, mode in enumerate(rng.permutation(MODES).tolist()):
                    p = pos[mode]
                    before = previous.get(mode)
                    start = perf_counter_ns()
                    value = decision(lib, mode, z[t], p, target, before)
                    ns = perf_counter_ns() - start
                    results[mode] = (order, ns, value)
                    del value
                ref = binary_dilation(current, BALL)
                for mode, (
                    order,
                    ns,
                    (proposal, blocked, a, count, edits),
                ) in results.items():
                    p = pos[mode]
                    assert np.array_equal(a, current) and np.array_equal(
                        blocked, ref[roi(p, 1)]
                    )
                    if count is not None:
                        assert edits == local + remote * (mode == "incremental")
                        if (t - 320) % 32 == 0:
                            assert np.array_equal(count, support(a))
                    after = p if ns > budget else proposal
                    pos[mode] = after
                    rows.append(
                        {
                            "scene": name,
                            "rep": rep,
                            "t": t,
                            "mode": mode,
                            "order": order,
                            "ns": ns,
                            "budget": budget,
                            "local": local,
                            "remote": remote,
                            "edits": edits,
                            "pre": number(p),
                            "proposal": number(proposal),
                            "after": number(after),
                            "blocked": int(ref[after]),
                            "error": int(np.square(np.subtract(after, target)).sum()),
                            "bits": int.from_bytes(
                                np.packbits(blocked).tobytes(), "big"
                            ),
                        }
                    )
                prev, base = results["incremental"][2][2:4]
                assert np.array_equal(base, results["paired"][2][3])
                del results
            print(name, rep, flush=True)
    save(out / "inputs.csv", manifest)
    save(out / "ticks.csv", rows)
    summarize(out, out)


def summarize(src, out):
    with (src / "ticks.csv").open() as f:
        rows = [
            {k: v if k in ("scene", "mode") else int(v) for k, v in r.items()}
            for r in csv.DictReader(f)
        ]
    assert len(rows) == 4 * 3 * 318 * 4
    totals = []
    for name in TUM:
        for rep in range(3):
            g = [r for r in rows if r["scene"] == name and r["rep"] == rep]
            arms = {m: [r for r in g if r["mode"] == m] for m in MODES}
            for m, arm in arms.items():
                assert [r["t"] for r in arm] == list(range(321, 639))
                p = number(START)
                for r in arm:
                    assert m == "paired" or p == r["pre"]
                    p = r["pre"] if r["ns"] > r["budget"] else r["proposal"]
                    assert p == r["after"]
            pairs = []
            for a, b, c, d in zip(*arms.values(), strict=True):
                assert sorted(r["order"] for r in (a, b, c, d)) == list(range(4))
                assert all(
                    a[k] == b[k]
                    for k in ("budget", "pre", "proposal", "bits", "local", "remote")
                )
                if a["local"] and a["remote"]:
                    pairs.append((a, b))
            for m, arm in arms.items():
                ns = np.array([r["ns"] for r in arm])
                rec = {
                    "scene": name,
                    "rep": rep,
                    "mode": m,
                    "mixed": len(pairs),
                    "active": sum(a["pre"] != a["proposal"] for a, b in pairs),
                    "median_ns": np.median(ns),
                    "p95_ns": np.percentile(ns, 95),
                    "late": sum(r["ns"] > r["budget"] for r in arm),
                    "fixed": int((ns > 33333333).sum()),
                    "blocked": sum(r["blocked"] for r in arm),
                    "error": sum(r["error"] for r in arm),
                }
                if m == "incremental":
                    rec.update(
                        full_only=sum(
                            a["after"] != b["after"] and a["ns"] > a["budget"]
                            for a, b in pairs
                        ),
                        paired_only=sum(
                            a["after"] != b["after"] and b["ns"] > b["budget"]
                            for a, b in pairs
                        ),
                        delta_ns=np.median([a["ns"] - b["ns"] for a, b in pairs])
                        if pairs
                        else "",
                    )
                    print(rec, flush=True)
                totals.append(rec)
    save(out / "summary.csv", totals)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    measure(Path(sys.argv[1]))
