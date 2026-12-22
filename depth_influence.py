"""Post hoc recording influence and forecast support; never change the V49 gate."""

import csv
import sys
from pathlib import Path

import numpy as np

from v37 import save


def run(root, out):
    with (root / "ticks.csv").open() as f:
        rows = list(csv.DictReader(f))
    clips = []
    effects = []
    for scene in dict.fromkeys(r["scene"] for r in rows):
        gains = []
        for case in ("sham", "slow", "fast"):
            g = [
                r
                for r in rows
                if r["scene"] == scene and r["case"] == case and int(r["t"]) >= 64
            ]
            assert len(g) == 80
            z, f, b, x, y = np.array(
                [
                    [float(r[k]) for r in g]
                    for k in ("sensor", "forecast", "frozen_forecast", "x", "frozen_x")
                ]
            )
            gains.append(1000 * np.mean(abs(y - z) - abs(x - z)))
            clips.append(
                {
                    "scene": scene,
                    "case": case,
                    "ticks": len(g),
                    "outside": int(sum(abs(z) > 1.5)),
                    "continued_at_limit": int(sum(abs(f) == 1.5)),
                    "frozen_at_limit": int(sum(abs(b) == 1.5)),
                }
            )
        effects.append([gains[1] - gains[0], gains[2] - gains[0]])
    omitted = []
    for i, r in enumerate(clips[::3]):
        slow, fast = np.delete(effects, i, axis=0).mean(0)
        omitted.append(
            {"omitted": r["scene"], "slow_interaction": slow, "fast_interaction": fast}
        )
    out.mkdir(parents=True, exist_ok=False)
    save(out / "support.csv", clips)
    save(out / "omitted.csv", omitted)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
