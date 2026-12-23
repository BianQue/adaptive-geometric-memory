import csv
import gzip
import json
import platform
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
import scipy

from volume import FINISH, METHODS, NATIVE, episode

FAMILIES = ("moving", "static", "clutter", "storm")
LIMITS = (0, 70, 150, 1000)
SEEDS = range(1000, 1032)
COLS = ["family", "seed", "rep", "us", "mode", "ticks", "goal", "contact", "missed", "builds", "init_ns", "geom_ns", "decision_ns", "sense_ns"]
FRAMES = ["family", "seed", "rep", "us", "mode", "tick", "x", "y", "z", "nx", "ny", "nz", "checksum", "init_ns", "builds", "geom_ns", "decision_ns", "sense_ns", "missed", "contact", "dx", "dy", "dz"]


def run(out, pilot=False):
    out.mkdir(exist_ok=False, parents=True)
    info = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "rust": subprocess.check_output(["rustc", "-V"], text=True).strip(),
        "platform": platform.platform(),
        "revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip() if Path(".git").exists() else "source archive",
    }
    (out / "host.json").write_text(json.dumps(info, indent=2) + "\n")
    for mode in METHODS:
        episode(0, "static", mode)
    rng = random.Random(8997)
    with (
        (out / "episodes.csv").open("w", newline="") as f,
        gzip.open(out / "steps.csv.gz", "wt", newline="", compresslevel=2) as log,
    ):
        table = csv.writer(f, lineterminator="\n")
        table.writerow(COLS)
        trace = csv.writer(log, lineterminator="\n")
        trace.writerow(FRAMES)
        for rep in range(1, 6):
            jobs = [
                (fam, i, u)
                for fam in FAMILIES
                for i in (range(2) if pilot else SEEDS)
                for u in LIMITS
            ]
            rng.shuffle(jobs)
            for fam, i, u in jobs:
                modes = list(NATIVE)
                if u == 0 and i in (0, 1, 1000, 1001):
                    modes = list(METHODS)
                rng.shuffle(modes)
                base = None
                for mode in modes:
                    data = episode(i, fam, mode, u * 1000)
                    if not u:
                        signature = [r[:8] + r[14:] for r in data]
                        if base is None:
                            base = signature
                        assert signature == base, (fam, i, mode)
                    key = [fam, i, rep, u, mode]
                    trace.writerows(key + r for r in data)
                    r = data[-1]
                    table.writerow(
                        key
                        + [len(data), int(r[4] >= FINISH and not r[14]), r[14]]
                        + [
                            sum(int(row[j]) for row in data)
                            for j in (13, 9, 8, 10, 11, 12)
                        ]
                    )
            f.flush()
            print("completed pass", rep, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--pilot" in sys.argv)
