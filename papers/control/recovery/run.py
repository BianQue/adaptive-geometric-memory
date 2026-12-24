"""Compare warm-cache write policies on the frozen scan windows."""

import csv
import hashlib
import json
import sys
import zipfile
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "data/planner/2dslam.zip"
SOURCE = "ce1971c8bb414bad95c194d161927b1f15a05ca6c488e7a0a15ec6925103765c"
PERIOD = (6, 9, 7, 10)
ORDER = [15, 16, 14, 17, 13, 18]


def value(fresh, i):
    return int(np.clip(fresh[i] - 4, 0, 60)) if i >= 0 else 0


def choose(view):
    distance = view[ORDER]
    score = np.clip(distance - 4, 0, 60)
    return ORDER[score.argmax()] if score.max() else -1


def simulate(scans, window, phase, burst, mode):
    cache = scans[0].copy()
    view = cache.copy()
    issued = choose(view)
    for t in range(1, 16):
        fresh = scans[t]
        cap = PERIOD[(t + phase) % 4]
        sweep = (t - 1) * 4 + np.arange(4)
        sector = (31 - sweep if window % 2 else sweep) % 32
        if t == 4 and burst:
            view[:] = fresh
        else:
            view[sector] = fresh[sector]
        dirty = np.flatnonzero(cache != view)
        ok = len(dirty) <= cap
        if ok or mode == "retain":
            cache[dirty[:cap]] = view[dirty[:cap]]
        if ok:
            issued = choose(cache)
        best = choose(fresh)

        yield (
            t,
            cap,
            len(dirty),
            int(ok),
            issued,
            best,
            value(fresh, best) - value(fresh, issued),
        )


def main(out):
    with ARCHIVE.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SOURCE:
            raise ValueError("Unrecognized 2dslam.zip")
    out.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(ARCHIVE) as z, (out / "ticks.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "site",
                "window",
                "phase",
                "burst",
                "mode",
                "t",
                "capacity",
                "dirty",
                "sent",
                "issued",
                "fresh",
                "loss",
            ]
        )
        for site in ("fr079", "intel", "mit"):
            beams = np.array(
                [
                    s["range_readings"]
                    for s in json.loads(z.read(site + "/test.json"))["scans"]
                ]
            )
            ranges = np.where((beams > 0) & (beams < 8), beams, 8.0)
            sectors = np.stack(
                [p.min(axis=1) for p in np.array_split(ranges, 32, axis=1)], axis=1
            )
            scans = np.floor(sectors * 20).astype(int)
            for i, phase, burst, mode in product(
                range(len(scans) // 16), range(4), range(2), ["retain", "rollback"]
            ):
                for row in simulate(scans[16 * i : 16 * i + 16], i, phase, burst, mode):
                    w.writerow((site, i, phase, burst, mode, *row))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
