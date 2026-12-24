"""Forward propagation. One key is (x, y, held); suffixes store shock indices."""

import csv
import sys
from collections import defaultdict
from functools import cache
from hashlib import sha256
from itertools import product
from math import prod
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "study"))
sys.dont_write_bytecode = True
from v51 import STEPS, observe, service

CASES = ["ring2", "ring3", "ring4", "grid", "Rc", "Rw", "Bc", "Bw", "Gc", "Gw", "S"]
METHODS = ["exact", "forced", "blind", "box", "last1", "last2"]


def scenario(name):
    if name == "grid":
        return 61, 59, 28, 14, range(0, 28, 4)
    if name.startswith("ring"):
        return 17, 1, 16, int(name[-1]), range(0, 16, 4)
    if name.startswith("G"):
        return 31, 29, 21, 8, range(0, 21, 3)
    return (
        23,
        1,
        18,
        11 if name == "S" else 3,
        range(9) if name[0] == "B" else range(0, 18, 2),
    )


def sensor(cols, t, x, y):
    if cols in (17, 61):
        return observe(cols == 61, t, x, y)
    if cols == 23:
        offsets = [(i, 0) for i in range(-5, 6)]
        marks = {0, 3, 6, 7, 12, 16, 18, 22, (5 * t + 2) % 23}
        view = bytes(1 + ((x + i) % 23 in marks) for i, _ in offsets)
        actions = (1, 3)
    else:
        offsets = [(i, j) for j in range(-2, 3) for i in range(-2, 3)]

        def marked(i, j):
            return (3 * i * i + 5 * i * j + 2 * j * j + 11 * i + 7 * j) % 41 < 13 or (
                i,
                j,
            ) == ((3 * t + 7) % 31, (5 * t + 4) % 29)

        view = bytes(1 + marked((x + i) % 31, (y + j) % 29) for i, j in offsets)
        actions = (1, 2, 3, 4)

    def score(a):
        u, v = STEPS[a]
        return sum(z for (i, j), z in zip(offsets, view) if i * u + j * v > 0)

    order = range(len(view))
    return view, order[::-1] if (x + y + t) % 2 else order, min(actions, key=score)


def cardinality(boxes):
    # Signed intersections of the union built so far, coalescing equal terms.
    terms = defaultdict(int)
    for b in set(boxes):
        changes = defaultdict(int)
        changes[b] += 1
        for a, weight in terms.items():
            overlap = bytes(x & y for x, y in zip(a, b))
            if 0 not in overlap:
                changes[overlap] -= weight
        for a, delta in changes.items():
            terms[a] += delta
            if not terms[a]:
                del terms[a]
    return sum(w * prod(map(int.bit_count, a)) for a, w in terms.items())


def covers(box, tags):
    return all(a & b == b for a, b in zip(box, tags, strict=True))


def layers(name):
    cols, rows, ticks, b, opportunities = scenario(name)
    zero = (0, 0, 0)
    first = sensor(cols, 0, 0, 0)[0]
    initial = first if name.endswith("w") or name == "S" else bytes([4]) * len(first)
    exact = forced = nominal = {(zero, initial): b""}
    blind = {zero}
    families = [{(zero, b""): initial} for _ in range(3)]
    for t in range(ticks):
        shifts = (0, 1, 3) if rows == 1 else range(5)
        if t not in opportunities:
            shifts = (0,)

        @cache
        def see(x, y, t=t):
            return sensor(cols, t, x, y)

        def move(x, y, u, e):
            return (
                (x + STEPS[u][0] + STEPS[e][0]) % cols,
                (y + STEPS[u][1] + STEPS[e][1]) % rows,
                u,
            )

        def advance(states, shocks, force=None):
            dest, outcomes = {}, set()
            for ((x, y, h), tags), word in states.items():
                view, order, plan = see(x, y)
                dirty = [i for i in order if view[i] != tags[i]]
                updated = bytearray(tags)
                for i in dirty[:b]:
                    updated[i] = view[i]
                sent = len(dirty) <= b if force is None else force
                outcomes.add(sent)
                for e in shocks:
                    key = move(x, y, plan if sent else h, e)
                    dest.setdefault((key, bytes(updated)), word + bytes([e]))
            return dest, outcomes

        nominal, (mask,) = advance(nominal, (0,))
        exact, bits = advance(exact, shifts)
        forced, _ = advance(forced, shifts, mask)
        blind = {
            move(x, y, u, e)
            for x, y, h in blind
            for u in {h, see(x, y)[2]}
            for e in shifts
        }
        for depth, src in enumerate(families):
            dest = {}
            for ((x, y, h), suffix), box in src.items():
                view, order, plan = see(x, y)
                for sent, updated in service(box, view, order, b):
                    for e in shifts:
                        tail = suffix
                        if depth and t in opportunities:
                            tail = (suffix + bytes([e]))[-depth:]
                        key = move(x, y, plan if sent else h, e), tail
                        if key in dest:
                            dest[key] = bytes(i | j for i, j in zip(dest[key], updated))
                        else:
                            dest[key] = updated
            families[depth] = dest
            for (key, tail), box in dest.items():
                assert key in blind and 0 not in box
                if depth:
                    parent = tail[-1:] if depth == 2 else b""
                    assert covers(families[depth - 1][key, parent], box)
            for (key, tags), word in exact.items():
                suffix = (
                    bytes(word[i] for i in opportunities if i <= t)[-depth:]
                    if depth
                    else b""
                )
                assert covers(dest[key, suffix], tags), (name, t, key, word)
        yield t, int(mask), int(len(bits) == 2), exact, forced, blind, families


def evaluate(name):
    prior = dict.fromkeys(METHODS, 1)
    evidence, examples = [], {}
    for t, mask, mixed, exact, forced, blind, families in layers(name):
        live = {k for k, _ in exact}
        cells = {k[:2] for k in live}
        width = len(next(iter(exact))[1])
        for method, states in zip(METHODS, (exact, forced, blind, *families)):
            groups = defaultdict(list)
            if method == "blind":
                for k in blind:
                    groups[k].append(bytes([7]) * width)
                raw = map(bytes, blind)
                size = len(blind) * 3**width
                assert live <= blind
            elif method in ("exact", "forced"):
                for k, tags in states:
                    groups[k].append(tags)
                raw = (bytes(k) + tags for k, tags in states)
                size = len(states)
            else:
                for (k, suffix), box in states.items():
                    groups[k].append(box)
                raw = (bytes(k) + suffix + box for (k, suffix), box in states.items())
                size = sum(map(cardinality, groups.values()))
            pairs = set(groups)
            positions = {k[:2] for k in pairs}
            lost = len(exact.keys() - forced.keys()) if method == "forced" else 0
            excess = size - len(exact) + lost
            evidence.append(
                {
                    "case": name,
                    "tick": t,
                    "nominal": mask,
                    "mixed": mixed,
                    "method": method,
                    "sources": prior[method],
                    "records": len(states),
                    "positions": len(positions),
                    "missing_pos": len(cells - positions),
                    "extra_pos": len(positions - cells),
                    "pairs": len(pairs),
                    "missing_pair": len(live - pairs),
                    "extra_pair": len(pairs - live),
                    "triples": size,
                    "missing_triple": lost,
                    "extra_triple": excess,
                    "sha256": sha256(b"".join(sorted(raw))).hexdigest(),
                }
            )
            prior[method] = len(states)
            if cells - positions and (method, "missing") not in examples:
                k, tags = min(s for s in exact if s[0][:2] not in positions)
                examples[method, "missing"] = t, bytes(k) + tags, exact[k, tags]
            if positions - cells and (method, "extra") not in examples:
                examples[method, "extra"] = t, bytes(min(positions - cells)), b""
            if excess and (method, "phantom") not in examples:

                def candidates(exact=exact, groups=groups):
                    for k in sorted(groups):
                        for box in sorted(groups[k]):
                            for parts in product(
                                *[[v for v in (1, 2, 4) if v & a] for a in box]
                            ):
                                if (k, bytes(parts)) not in exact:
                                    yield bytes(k) + bytes(parts)

                examples[method, "phantom"] = t, next(candidates()), b""
    witnesses = [
        {
            "case": name,
            "method": m,
            "error": e,
            "tick": t,
            "state": s.hex(),
            "word": w.hex(),
        }
        for (m, e), (t, s, w) in sorted(examples.items())
    ]
    totals = []
    for method in METHODS:
        rows = [r for r in evidence if r["method"] == method]
        sums = {
            f: sum(r[f] for r in rows)
            for f in rows[0]
            if f not in {"case", "method", "tick", "nominal", "records", "sha256"}
        }
        totals.append(
            dict(case=name, method=method, peak=max(r["records"] for r in rows), **sums)
        )
    return evidence, totals, witnesses


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    files = {"layers": [], "summary": [], "examples": []}
    for name in CASES:
        for rows, data in zip(files.values(), evaluate(name)):
            rows.extend(data)
        print(name, "complete", flush=True)
    for stem, rows in files.items():
        with (out / (stem + ".csv")).open("w", encoding="ascii", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("usage: python run.py FRESH_DIRECTORY (assertions required)")
    run(Path(sys.argv[1]))
