"""V51. Forward boxes over retained tags. Exact and forced runs are scoring oracles."""

import csv
import sys
from functools import lru_cache
from hashlib import sha256
from math import prod
from pathlib import Path

# Each tag is a subset of {zero, one, empty}, encoded by the bits 1, 2, 4.
STEPS = ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1))
OFFSETS = [(x, y) for y in range(-3, 4) for x in range(-3, 4)]
HALVES = [
    [i for i, (x, y) in enumerate(OFFSETS) if x * u + y * v > 0] for u, v in STEPS
]


def service(box, view, order, budget):
    """Yield the tight coordinate hull for each feasible service bit."""
    minimum = sum(not (a & v) for a, v in zip(box, view))
    maximum = sum(a != v for a, v in zip(box, view))
    if minimum <= budget:
        yield True, view
    if maximum <= budget:
        return
    miss = bytearray(len(view))
    lo = hi = 0  # Range of dirty counts before this slot.
    for i in order:
        a, v = box[i], view[i]
        dirty = a & ~v
        after = maximum - hi - bool(dirty)
        if hi >= budget:
            miss[i] = dirty
        clean_miss = (a & v) and hi + after > budget
        repaired_miss = (
            dirty and lo < budget and min(hi, budget - 1) + 1 + after > budget
        )
        if clean_miss or repaired_miss:
            miss[i] |= v
        lo += not (a & v)
        hi += bool(dirty)
    yield False, bytes(miss)


@lru_cache(maxsize=4096)
def observe(grid, t, x, y):
    if not grid:
        markers = {1, 4, 5, 9, 13, (2 * t + 3) % 17}
        view = bytes(1 + ((x + i) % 17 in markers) for i in range(-4, 5))
        return view, range(9), 1 if sum(view[5:]) <= sum(view[:4]) else 3
    moving = ((2 * t + 3) % 61, (3 * t + 1) % 59)
    view = bytearray()
    for dx, dy in OFFSETS:
        i, j = (x + dx) % 61, (y + dy) % 59
        on = (17 * i + 31 * j + 7 * i * j + i * i + 3 * j * j) % 37 < 8 or (
            i,
            j,
        ) == moving
        view.append(1 + on)
    order = range(49) if (x + y + t) % 2 == 0 else range(48, -1, -1)
    plan = min(range(1, 5), key=lambda a: sum(view[i] for i in HALVES[a]))
    return bytes(view), order, plan


def move(grid, x, y, action, shocks):
    dx, dy = STEPS[action]
    for ex, ey in shocks:
        yield (
            (x + dx + ex) % (61 if grid else 17),
            (y + dy + ey) % (59 if grid else 1),
            action,
        )


def advance_boxes(states, grid, t, budget, shocks):
    result = {}
    for (x, y, hold), box in states.items():
        view, order, plan = observe(grid, t, x, y)
        for sent, tags in service(box, view, order, budget):
            for key in move(grid, x, y, plan if sent else hold, shocks):
                if key in result:
                    result[key] = bytes(a | b for a, b in zip(result[key], tags))
                else:
                    result[key] = tags
    return result


def advance_exact(states, grid, t, budget, shocks, force=None):
    result, bits = set(), set()
    for (x, y, hold), tags in states:
        view, order, plan = observe(grid, t, x, y)
        dirty = [i for i in order if tags[i] != view[i]]
        built = bytearray(tags)
        for i in dirty[:budget]:
            built[i] = view[i]
        sent = len(dirty) <= budget if force is None else force
        bits.add(sent)
        built = bytes(built)
        result.update(
            (k, built) for k in move(grid, x, y, plan if sent else hold, shocks)
        )
    return result, bits


def run_case(grid, budget):
    name = "grid" if grid else f"ring{budget}"
    width = 49 if grid else 9
    start = (0, 0, 0)
    boxes = {start: bytes([4]) * width}
    blind = {start}
    nominal = exact = forced = set(boxes.items())
    for t in range(28 if grid else 16):
        sizes = [len(s) for s in (exact, boxes, blind, forced)]
        shocks = STEPS if grid else (STEPS[0], STEPS[1], STEPS[3])
        if t % 4:
            shocks = STEPS[:1]
        boxes = advance_boxes(boxes, grid, t, budget, shocks)
        blind = {
            k
            for x, y, h in blind
            for a in (h, observe(grid, t, x, y)[2])
            for k in move(grid, x, y, a, shocks)
        }
        nominal, mask = advance_exact(nominal, grid, t, budget, STEPS[:1])
        (sent,) = mask
        exact, bits = advance_exact(exact, grid, t, budget, shocks)
        forced, _ = advance_exact(forced, grid, t, budget, shocks, sent)
        live = {k for k, _ in exact}
        positions = {k[:2] for k in live}
        omitted = sum(
            k not in boxes or any(not (a & b) for a, b in zip(tags, boxes[k]))
            for k, tags in exact
        )
        assert boxes.keys() <= blind and not omitted
        methods = [
            ("exact", exact, live, len(exact), 0),
            (
                "box",
                boxes.items(),
                set(boxes),
                sum(prod(map(int.bit_count, b)) for b in boxes.values()),
                omitted,
            ),
            (
                "blind",
                ((k, b"") for k in blind),
                blind,
                len(blind) * 3**width,
                sum(k not in blind for k, _ in exact),
            ),
            (
                "forced",
                forced,
                {k for k, _ in forced},
                len(forced),
                len(exact - forced),
            ),
        ]
        for sources, (method, states, pairs, triples, missed) in zip(sizes, methods):
            cells = {k[:2] for k in pairs}
            digest = sha256()
            for key, tags in sorted(states):
                digest.update(bytes(key) + tags)
            yield {
                "case": name,
                "tick": t,
                "nominal": int(sent),
                "mixed": int(len(bits) == 2),
                "method": method,
                "sources": sources,
                "records": len(pairs) if method in ("box", "blind") else triples,
                "positions": len(cells),
                "missing_pos": len(positions - cells),
                "extra_pos": len(cells - positions),
                "pairs": len(pairs),
                "missing_pair": len(live - pairs),
                "extra_pair": len(pairs - live),
                "triples": triples,
                "missing_triple": missed,
                "extra_triple": triples - len(exact) + missed,
                "sha256": digest.hexdigest(),
            }


def run(out):
    out.mkdir(exist_ok=True, parents=True)
    layers, summary = [], []
    for b in (2, 3, 4, 14):
        rows = list(run_case(b == 14, b))
        layers.extend(rows)
        for method in ("exact", "box", "blind", "forced"):
            group = [r for r in rows if r["method"] == method]
            totals = {
                k: sum(r[k] for r in group)
                for k in group[0]
                if k not in ("case", "tick", "nominal", "method", "records", "sha256")
            }
            summary.append(
                dict(
                    case=rows[0]["case"],
                    method=method,
                    peak=max(r["records"] for r in group),
                    **totals,
                )
            )
        _, box, blind, _ = summary[-4:]
        passed = (
            blind["extra_pos"] > 0 and 4 * box["extra_pos"] <= 3 * blind["extra_pos"]
        )
        print(
            box["case"],
            "precision",
            passed,
            "extras",
            box["extra_pos"],
            "vs",
            blind["extra_pos"],
        )
    for name, rows in [("layers", layers), ("summary", summary)]:
        with (out / f"{name}.csv").open("w", newline="", encoding="ascii") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
