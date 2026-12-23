"""Audit V51 without importing its solver. Pack one byte per slot into an integer."""

import csv
import sys
from ast import literal_eval
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import product
from math import prod
from pathlib import Path

import v45

VECTORS = [0, 1, 1j, -1, -1j]


def split(tags, view, order, b):
    # At each dirty count retain the union of all output prefixes. A count
    # above b stays above b and never permits another repair.
    prefixes = {0: 0}
    for i in order:
        bit = view[i] << (8 * i)
        stale = (tags & (255 << (8 * i))) & ~bit
        following = defaultdict(int)
        for n, prefix in prefixes.items():
            if tags & bit:
                following[n] |= prefix | bit
            if stale:
                following[min(n + 1, b + 1)] |= prefix | (bit if n < b else stale)
        prefixes = following
    if b + 1 in prefixes:
        yield False, prefixes.pop(b + 1)
    if prefixes:
        yield True, int.from_bytes(view, "little")


def replay(b):
    grid = b == 14
    width = 49 if grid else 9
    cols, rows = (61, 59) if grid else (17, 1)
    steps = VECTORS if grid else [0, 1, -1]
    if grid:
        fixed = {
            complex(x, y)
            for x in range(cols)
            for y in range(rows)
            if (x * (x + 7 * y + 17) + y * (3 * y + 31)) % 37 <= 7
        }
        offsets = [complex(x, y) for y, x in product(range(-3, 4), repeat=2)]
    else:
        fixed = {1, 4, 5, 9, 13}
        offsets = list(range(-4, 5))
    initial = int.from_bytes(bytes([4]) * width, "little")
    exact = forced = nominal = {(0, 0, initial)}
    boxes = {(0, 0): initial}
    blind = set(boxes)

    def wrap(p):
        return complex(p.real % cols, p.imag % rows)

    for t in range(28 if grid else 16):
        marks = fixed | {wrap(complex(3 + 2 * t, 1 + 3 * t))}
        shocks = steps if t % 4 == 0 else [0]

        @lru_cache(None)
        def sense(p, marks=marks, t=t):
            lit = [i for i, delta in enumerate(offsets) if wrap(p + delta) in marks]
            view = bytearray([1]) * width
            for i in lit:
                view[i] = 2

            def score(step):
                return sum((offsets[i] / step).real > 0 for i in lit)

            order = range(width)
            if grid and (p.real + p.imag + t) % 2:
                order = order[::-1]
            return view, order, min(steps[1:], key=score)

        def simulate(states, errors, force=None):
            following, bits = set(), set()
            for p, h, cache in states:
                view, order, plan = sense(p)
                remaining = b
                built = bytearray(cache.to_bytes(width, "little"))
                for i in order:
                    if built[i] != view[i] and remaining:
                        built[i] = view[i]
                        remaining -= 1
                ready = built == view if force is None else force
                bits.add(ready)
                u = plan if ready else h
                for error in errors:
                    following.add(
                        (wrap(p + u + error), u, int.from_bytes(built, "little"))
                    )
            return following, bits

        nominal, flags = simulate(nominal, [0])
        (mask,) = flags
        exact, outcomes = simulate(exact, shocks)
        forced, _ = simulate(forced, shocks, mask)
        following = defaultdict(int)
        for (p, h), tags in boxes.items():
            view, order, plan = sense(p)
            for delivered, built in split(tags, view, order, b):
                u = plan if delivered else h
                for e in shocks:
                    following[wrap(p + u + e), u] |= built
        boxes = dict(following)
        blind = {
            (wrap(p + u + e), u)
            for p, h in blind
            for u in {h, sense(p)[2]}
            for e in shocks
        }
        assert boxes.keys() <= blind
        assert all(
            (p, h) in boxes and tags & boxes[p, h] == tags for p, h, tags in exact
        )
        yield mask, outcomes, exact, forced, boxes, blind


def read(path):
    with path.open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def check_ring(t, mask, outcomes, exact, forced, original, words):
    assert int(original["nominal"]) == mask
    assert outcomes == {d[t] for _, d in words["live"]}
    for method, states in [("live", exact), ("forced", forced)]:
        positions = {p.real for p, _, _ in states}
        assert positions == set(literal_eval(original[method]))
        assert positions == {path[t] for path, _ in words[method]}
        assert len(states) == int(original[method + "_n"])


def fingerprint(states, width):
    raw = sorted(
        bytes([int(p.real), int(p.imag), VECTORS.index(h)])
        + cache.to_bytes(width, "little")
        for p, h, cache in states
    )
    return sha256(b"".join(raw)).hexdigest()


def audit(out):
    old = {
        (int(r["budget"]), int(r["tick"])): r
        for r in read(Path(__file__).parent / "volume_results/v45/sets.csv")
    }
    layers = iter(read(out / "layers.csv"))
    summary = iter(read(out / "summary.csv"))
    for b in [2, 3, 4, 14]:
        case = "grid" if b == 14 else "ring" + str(b)
        width = 49 if b == 14 else 9
        methods = ["exact", "box", "blind", "forced"]
        prior = dict.fromkeys(methods, 1)
        totals = {m: defaultdict(int) for m in methods}
        if b != 14:
            schedule = [int(old[b, t]["nominal"]) for t in range(16)]
            words = {
                name: [v45.walk(b, w, mask) for w in product((-1, 0, 1), repeat=4)]
                for name, mask in [("live", None), ("forced", schedule)]
            }
        for t, (mask, bits, live, forced, boxes, blind) in enumerate(replay(b)):
            if b != 14:
                check_ring(t, mask, bits, live, forced, old[b, t], words)
            live_pairs = {(p, h) for p, h, _ in live}
            live_cells = {p for p, h in live_pairs}
            records = [
                live,
                [(p, h, a) for (p, h), a in boxes.items()],
                [(p, h, 0) for p, h in blind],
                forced,
            ]
            for method, states in zip(methods, records):
                pairs = {(p, h) for p, h, _ in states}
                cells = {p for p, h in pairs}
                count = len(states)
                if method == "blind":
                    count *= 3**width
                if method == "box":
                    count = sum(
                        prod(c.bit_count() for c in a.to_bytes(width, "little"))
                        for a in boxes.values()
                    )
                lost = len(live - forced) if method == "forced" else 0
                metrics = {
                    "sources": prior[method],
                    "mixed": int(len(bits) > 1),
                    "positions": len(cells),
                    "pairs": len(pairs),
                    "triples": count,
                    "missing_triple": lost,
                    "extra_triple": count - (len(live) - lost),
                    "missing_pos": len(live_cells - cells),
                    "extra_pos": len(cells - live_cells),
                    "missing_pair": len(live_pairs - pairs),
                    "extra_pair": len(pairs - live_pairs),
                }
                row = dict(
                    case=case,
                    method=method,
                    tick=t,
                    nominal=int(mask),
                    records=len(states),
                    sha256=fingerprint(states, 0 if method == "blind" else width),
                    **metrics,
                )
                actual = next(layers)
                assert {k: str(v) for k, v in row.items()} == actual, (
                    case,
                    t,
                    method,
                    row,
                    actual,
                )
                prior[method] = len(states)
                total = totals[method]
                total["peak"] = max(total["peak"], len(states))
                for k, v in metrics.items():
                    total[k] += v
        for m in methods:
            assert next(summary) == dict(
                case=case, method=m, **{k: str(v) for k, v in totals[m].items()}
            )
        extra = totals["blind"]["extra_pos"]
        assert extra > 0 and 4 * totals["box"]["extra_pos"] <= 3 * extra
        print(
            case,
            t + 1,
            "layers verified, excess removed",
            f"{1 - totals['box']['extra_pos'] / extra:.2%}",
        )
    assert not list(layers) and not list(summary)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    audit(Path(sys.argv[1]))
