import sys
from pathlib import Path

import numpy as np

from depth_stream import TUM, read_movie
from motion_blocks import Policy, losses
from planner_run import save


def run(out):
    out.mkdir(exist_ok=False, parents=True)
    rows = []
    totals = []
    manifest = []
    for name in TUM:
        z, _, meta = read_movie(name, 320)
        assert len(z) == 320
        manifest.extend(meta)
        tiles = (
            z.reshape(320, 12, 40, 16, 40)
            .transpose(0, 1, 3, 2, 4)
            .reshape(320, 192, 1600)
        )
        for start in [0, 160]:
            for label, m, reserve in [
                ("greedy", "learn", 0),
                ("guard", "learn", 12),
                ("lottery", "rand281", 12),
                ("cycle", "cyclic", 0),
            ]:
                policy = Policy(m, tiles[start])
                last = np.zeros(192, int)
                block = []
                for t in range(1, 160):
                    ids, x = policy.choose(t, reserve)
                    assert len(set(ids)) == 24
                    current = tiles[start + t]
                    policy.update(t, ids, x, current[ids].copy())
                    last[ids] = t
                    age = int(t - min(last))
                    assert not reserve or age <= 15
                    assert np.array_equal(
                        policy.cache, tiles[start + last, np.arange(192)]
                    )
                    loss, flips, valid = losses(current, policy.cache)
                    block.append(
                        {
                            "scene": name,
                            "start": start,
                            "mode": label,
                            "t": t,
                            "age": age,
                            "cost": int(loss.sum()),
                            "flips": int(flips),
                            "valid": int(valid),
                            "selected": " ".join(map(str, ids)),
                        }
                    )
                rows.extend(block)
                cost = sum(r["cost"] for r in block)
                flips = sum(r["flips"] for r in block)
                totals.append(
                    {
                        "scene": name,
                        "start": start,
                        "mode": label,
                        "loss": cost / (159 * 192 * 800000),
                        "flips": flips / (159 * 307200),
                        "valid_mm": (cost - 500 * flips)
                        / sum(r["valid"] for r in block),
                        "never": int(sum(last == 0)),
                        "age": max(r["age"] for r in block),
                    }
                )
            print(
                name,
                start,
                [(r["mode"], round(r["loss"], 6), r["age"]) for r in totals[-4:]],
                flush=True,
            )
    save(out / "ticks.csv", rows)
    save(out / "inputs.csv", manifest)
    save(out / "summary.csv", totals)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
