"""V26: paired-world reachability with an observation-dependent split."""

import csv
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter

from planner_run import save
from volume_evidence import feasible, inflate
from volume_gantry import START, Shelf
from volume_gantry_verify import bits, point, ring
from volume_unseen import SEEDS, scene

PAIRS = (("matched", "speed"), ("novel", "reversed"))
RADII = (0, 1, 2, 4, 8)


def neighbourhood(v):
    return v | ring(v)


def before(next_pair, occupied, pickup, place):
    empty, loaded = next_pair
    full = inflate(occupied, True)
    loaded_targets = (loaded | place) & ~full
    empty_targets = ((empty & ~pickup) | (loaded_targets & pickup)) & ~occupied
    return (
        neighbourhood(empty_targets) & ~occupied & ~pickup,
        neighbourhood(loaded_targets) & ~full,
    )


def backward(frames, pickup, place):
    winning = [(0, 0)]
    for a in reversed(frames):
        winning.append(before(winning[-1], a, pickup, place))
    return winning[::-1]


def visible_difference(a, b, r):
    diff = np.logical_xor(a, b)
    # Full-height shelves make every difference independent of z.
    assert np.all(diff == diff[0])
    mask = maximum_filter(diff[0], size=2 * r + 1, mode="constant", cval=0)
    return bits(np.broadcast_to(mask, diff.shape))


def analyze(world, left, right):
    start = point(START)
    pick = point(world.pick)
    place = point(world.place)
    a, b = ([bits(x) for x in boards] for boards in (left, right))
    union = [x | y for x, y in zip(a, b, strict=True)]
    first = backward(a, pick, place)
    second = backward(b, pick, place)
    blind = backward(union, pick, place)
    independent = []
    for frames, win in ((a, first), (b, second), (union, blind)):
        timer = feasible(frames, world.pick, world.place)
        assert bool(timer) == bool(win[0][0] & start)
        independent.append(timer)
    both = int(all(independent[:2]))
    common = int(bool(independent[2]))
    d = {
        "left_by": independent[0],
        "right_by": independent[1],
        "blind_by": independent[2],
        "both": both,
        "blind": common,
    }
    previous = common
    for radius in RADII:
        reveal = [
            visible_difference(x, y, radius) for x, y in zip(left, right, strict=True)
        ]
        value = (0, 0)
        for t in reversed(range(len(union))):
            unsplit = before(value, union[t], pick, place)
            value = tuple(
                (unsplit[k] & ~reveal[t]) | (first[t][k] & second[t][k] & reveal[t])
                for k in (0, 1)
            )
        win = int(bool(value[0] & start))
        assert previous <= win <= both
        previous = win
        # Forward check: the first observed difference permits two winning continuations.
        empty, loaded = start, 0
        split = -1
        for t, u in enumerate(union):
            if (
                (empty & first[t][0] & second[t][0])
                | (loaded & first[t][1] & second[t][1])
            ) & reveal[t]:
                split = t
                break
            full = inflate(u, True)
            empty = neighbourhood(empty & ~u & ~reveal[t]) & ~u
            loaded = (
                neighbourhood(loaded & ~full & ~reveal[t]) | (empty & pick)
            ) & ~full
            empty &= ~pick
            if loaded & place:
                break
        assert win == int(common or split >= 0)
        if radius == 0:
            assert win == common
        d[f"r{radius}"] = win
        d[f"first{radius}"] = split
    return d


def run(out):
    out.mkdir(exist_ok=False, parents=True)
    rows = []
    totals = []
    with Path("volume_results/unseen/schedules.csv").open() as f:
        times = {
            (int(r["seed"]), r["case"]): int(r["earliest"]) for r in csv.DictReader(f)
        }
    assert len(times) == 4 * len(SEEDS)
    for l, r in PAIRS:
        for s in SEEDS:
            world = Shelf(s)
            x, y = (list(scene(s, c, world, True)) for c in (l, r))
            d = analyze(world, x, y)
            assert d["left_by"] == times[s, l] and d["right_by"] == times[s, r]
            rows.append({"seed": s, "left": l, "right": r, **d})
        group = [row for row in rows if row["left"] == l]
        totals.append(
            {
                "left": l,
                "right": r,
                "n": len(group),
                **{
                    k: sum(row[k] for row in group)
                    for k in ["blind", "r0", "r1", "r2", "r4", "r8", "both"]
                },
            }
        )
    save(out / "pairs.csv", rows)
    save(out / "summary.csv", totals)
    print((out / "summary.csv").read_text(), flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(Path(sys.argv[1]))
