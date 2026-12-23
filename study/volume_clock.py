"""Measured decision slices, with no in-loop reference queries (V8)."""

import csv
import gzip
import hashlib
import json
import platform
import random
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import mujoco
import numpy as np

from volume import LIB
from volume_dynamics import run_episode, scene

SEEDS = range(10000, 10064)
PASSES = range(1, 6)
SLICES = (70, 100, 130, 1000)
ARMS = [
    (case, mode) for case in ("intact", "burst", "spaced") for mode in ("cache", "roi")
]
FIELDS = [
    "seed",
    "us",
    "case",
    "mode",
    "phase",
    "tick",
    "x",
    "y",
    "z",
    "px",
    "py",
    "pz",
    "ax",
    "ay",
    "az",
    "late",
    "ns",
    "builds",
    "qx",
    "qy",
    "qz",
    "vx",
    "vy",
    "vz",
    "contact",
    "goal",
    "checksum",
]


class Edits:
    def __init__(self, case, phase):
        stride = {"intact": 0, "burst": 1, "spaced": 10}[case]
        self.times = (
            {1 + (phase + j * stride) % 60 for j in range(6)} if stride else set()
        )

    def observe(self, t, pos, obs):
        if t in self.times:
            obs[:, 1 if pos[1] >= 24 else 46, 18] ^= True


def jobs():
    phases = dict(
        zip(
            SEEDS,
            np.random.default_rng(48301).integers(60, size=len(SEEDS)).tolist(),
            strict=True,
        )
    )
    rng = random.Random(361871)
    blocks = [(s, u) for s in SEEDS for u in SLICES]
    for rep in PASSES:
        rng.shuffle(blocks)
        yield (
            rep,
            [
                (s, u, c, m, phases[s])
                for s, u in blocks
                for c, m in rng.sample(ARMS, len(ARMS))
            ],
        )


def measure(out):
    import psutil

    if not __debug__:
        raise ValueError("enable assertions")
    out.mkdir(parents=True, exist_ok=False)
    model = scene()

    def digest(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    meta = {
        "os": platform.platform(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "mujoco": mujoco.__version__,
        "psutil": psutil.__version__,
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
        if Path(".git").exists()
        else None,
        "compiler": subprocess.check_output(["rustc", "--version"], text=True).strip(),
        "kernel": digest(LIB),
        "sources": {
            p: digest(p)
            for p in ("volume.rs", "volume.py", "volume_dynamics.py", "volume_clock.py")
        },
        "passes": [],
    }
    for mode in ("cache", "roi"):
        run_episode(
            model,
            0,
            mode,
            100,
            "coast",
            intervention=Edits("spaced", 0),
            timed_edits=True,
        )
    for rep, order in jobs():
        name = f"pass{rep}.csv.gz"
        start = datetime.now(UTC).isoformat()
        psutil.cpu_percent()
        t = time.perf_counter()
        count = 0
        with gzip.open(out / name, "wt", newline="", compresslevel=2) as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(FIELDS)
            for key in order:
                s, u, c, m, phase = key
                rows = run_episode(
                    model,
                    s,
                    m,
                    u,
                    "coast",
                    intervention=Edits(c, phase),
                    timed_edits=True,
                )
                count += len(rows)
                w.writerows([*key, *r] for r in rows)
        entry = {
            "pass": rep,
            "start_utc": start,
            "seconds": time.perf_counter() - t,
            "cpu_pct": psutil.cpu_percent(),
            "ticks": count,
            "sha256": digest(out / name),
        }
        meta["passes"].append(entry)
        (out / "host.json").write_text(json.dumps(meta, indent=2) + "\n")
        print(entry, flush=True)


if __name__ == "__main__":
    measure(Path(sys.argv[1]))
