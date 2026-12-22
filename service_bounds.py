"""Post hoc checks for prefix service and held-command deviation. No simulator import."""

import csv
import gzip
import itertools
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from planner_run import save

ROOT = Path("volume_results")


def exhaustive():
    # Maximal non-delivery path for any cancellations and prefetch credits.
    seen = 0
    for w in range(1, 5):
        for start in range(w + 1):
            for spec in itertools.product(
                itertools.product(range(3), range(3)), repeat=4
            ):
                upper = start
                possible = set(range(start + 1))
                for b, a in spec:
                    seen += 1
                    alive = {d for d in possible if d > b}
                    assert bool(alive) == (upper > b)
                    if not alive:
                        break
                    possible = {z for d in alive for z in range(min(w, d - b + a) + 1)}
                    upper = min(w, upper + a - b)
                    assert max(possible) == upper
    return seen


def traces(folder):
    with gzip.open(ROOT / folder / "trace.csv.gz", "rt") as f:
        yield from itertools.groupby(
            csv.DictReader(f),
            lambda r: (
                r["seed"],
                r.get("case", r.get("n")),
                r["mode"],
                r.get("discard", ""),
            ),
        )


def service():
    totals = []
    for folder in ["partial", "versions", "camera", "empty"]:
        stats = defaultdict(lambda: [0] * 7)
        for (_, case, mode, _), g in traces(folder):
            if mode in ("unlimited", "discard"):
                continue
            s = stats[case, mode]
            previous = streak = 0
            s[0] += 1
            for t, r in enumerate(g):
                d, b, late = (int(r[k]) for k in ["dirty", "built", "late"])
                assert t == int(r["tick"]) and 0 <= d <= 23
                if not t:
                    assert not late and b == d
                    continue
                assert b == min(d, 4) and late == (d > 4)
                net = d - previous
                if late:
                    if streak == 0:
                        upper = d
                    else:
                        upper = min(23, upper - 4 + max(0, net))
                    assert upper >= d > 4
                    if folder == "partial" and case == "intact":
                        assert net <= 3
                streak = streak + 1 if late else 0
                previous = d - b
                s[1] += 1
                s[2] += late
                s[3] += net > 3
                s[4] = max(s[4], net)
                s[5] = max(s[5], streak)
                s[6] += streak >= 20
        for (c, m), v in stats.items():
            totals.append(
                {
                    "source": folder,
                    "condition": c,
                    "mode": m,
                    **dict(
                        zip(
                            [
                                "episodes",
                                "boundaries",
                                "late",
                                "over_three",
                                "max_net",
                                "longest",
                                "beyond_19",
                            ],
                            v,
                            strict=True,
                        )
                    ),
                }
            )
    return totals


def deviation():
    rho = 1 / 1.2
    gain = rho**10
    tail = 0.01 * rho * (1 - gain) / (1 - rho)
    result = []
    for (seed, c, m, rollback), g in traces("commit"):
        if m != "cache":
            continue
        position = np.array([0.6, 2.4, 1.8])
        v = np.zeros(3)
        err = velocity = 0.0
        changes = misses = free = 0
        peak = 0.0
        prev = np.zeros(3)
        for t, r in enumerate(g):
            assert int(r["tick"]) == t
            issued = np.array([int(r["a" + k]) for k in "xyz"])
            proposed = np.array([int(r["p" + k]) for k in "xyz"])
            late = int(r["late"])
            assert np.array_equal(issued, prev if late else proposed)
            prev = issued
            if int(r["contact"]):
                break
            changed = int(not np.array_equal(issued, proposed))
            changes += changed
            misses += late
            velocity = gain * velocity + (1 - gain) * 2 * changed
            err += 0.1 * 2 * changed
            position = position + tail * v + (0.1 - tail) * proposed
            v = gain * v + (1 - gain) * proposed
            gap = max(abs(position - np.array([float(r["q" + k]) for k in "xyz"])))
            dv = max(abs(v - np.array([float(r["v" + k]) for k in "xyz"])))
            assert gap <= err + 1e-10 and dv <= velocity + 1e-10
            peak = max(peak, gap)
            free += 1
        result.append(
            {
                "seed": seed,
                "case": c,
                "rollback": rollback,
                "free_ticks": free,
                "misses": misses,
                "changes": changes,
                "peak_m": peak,
                "bound_m": err,
            }
        )
    assert (
        len(result)
        == len({(r["seed"], r["case"], r["rollback"]) for r in result})
        == 768
    )
    return result


def main(out):
    out.mkdir(parents=True, exist_ok=False)
    print("Prefix states:", exhaustive())
    rows = service()
    save(out / "service.csv", rows)
    print("Service boundaries:", sum(r["boundaries"] for r in rows))
    rows = deviation()
    save(out / "deviation.csv", rows)
    print("Noncontact ticks:", sum(r["free_ticks"] for r in rows))
    for c, d in itertools.product(["burst", "spaced"], ["0", "1"]):
        g = [r for r in rows if r["case"] == c and r["rollback"] == d]
        print(
            c,
            d,
            [
                (k, np.median([r[k] for r in g]), max(r[k] for r in g))
                for k in ["peak_m", "bound_m"]
            ],
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main(Path(sys.argv[1]))
