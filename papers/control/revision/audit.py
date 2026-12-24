"""Independent audit: complex positions, packed tags, dirty-count DP, disjoint counting."""

import csv
import sys
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
from itertools import product
from math import prod
from pathlib import Path

V = (0, 1, 1j, -1, -1j)
METHODS = ("exact", "forced", "blind", "box", "last1", "last2")
CASES = {
    "ring2": (17, 1, 4, 2, 16, 4),
    "ring3": (17, 1, 4, 3, 16, 4),
    "ring4": (17, 1, 4, 4, 16, 4),
    "grid": (61, 59, 3, 14, 28, 4),
    "Rc": (23, 1, 5, 3, 18, 2),
    "Rw": (23, 1, 5, 3, 18, 2),
    "Bc": (23, 1, 5, 3, 18, 1),
    "Bw": (23, 1, 5, 3, 18, 1),
    "Gc": (31, 29, 2, 8, 21, 3),
    "Gw": (31, 29, 2, 8, 21, 3),
    "S": (23, 1, 5, 11, 18, 2),
}


def split(tags, view, order, budget):
    # Count b+1 absorbs all larger counts. Equal counts allow identical continuations.
    states = {0: 0}
    for i in order:
        bit = view[i] << (8 * i)
        wrong = (tags & (7 << (8 * i))) ^ (tags & bit)
        after = defaultdict(int)
        for n, prefix in states.items():
            if tags & bit:
                after[n] |= prefix | bit
            if wrong:
                after[min(n + 1, budget + 1)] |= prefix | (bit if n < budget else wrong)
        states = after
    if budget + 1 in states:
        yield False, states.pop(budget + 1)
    if states:
        yield True, int.from_bytes(view, "little")


def count(products):
    @cache
    def visit(active):
        if len(active) == 1:
            return prod(map(int.bit_count, next(iter(active))))
        pieces = Counter()
        # Each first symbol contributes independently even when the tails coincide.
        for v in (1, 2, 4):
            pieces[frozenset(b[1:] for b in active if b[0] & v)] += 1
        return sum(mult * visit(tail) for tail, mult in pieces.items() if tail)

    answer = visit(frozenset(products))
    visit.cache_clear()
    return answer


def replay(name, params):
    cols, rows, radius, b, horizon, period = params
    axes = V[1:] if rows > 1 else (1, -1)
    span = range(-radius, radius + 1)
    offsets = [complex(x, y) for y in (span if rows > 1 else [0]) for x in span]
    width = len(offsets)
    if cols == 17:
        fixed = {1, 4, 5, 9, 13}
    elif cols == 23:
        fixed = {0, 3, 6, 7, 12, 16, 18, 22}
    else:
        fixed = set()
        for x, y in product(range(cols), range(rows)):
            v = (
                x * (x + 7 * y + 17) + y * (3 * y + 31)
                if cols == 61
                else x * (3 * x + 5 * y + 11) + y * (2 * y + 7)
            )
            if v % 37 <= 7 if cols == 61 else v % 41 <= 12:
                fixed.add(complex(x, y))

    def wrap(z):
        return complex(z.real % cols, z.imag % rows)

    for t in range(horizon):
        moving = {
            17: 3 + 2 * t,
            23: 2 + 5 * t,
            31: (7 + 4j) + (3 + 5j) * t,
            61: (3 + 1j) + (2 + 3j) * t,
        }
        marks = fixed | {wrap(moving[cols])}
        options = (0, *axes) if t % period == 0 and (period != 1 or t < 9) else (0,)

        @cache
        def sense(p, marks=marks, t=t):
            on = [wrap(p + delta) in marks for delta in offsets]

            def score(direction):
                return sum(
                    flag
                    for flag, delta in zip(on, offsets)
                    if (delta / direction).real > 0
                )

            reverse = cols != 17 and (p.real + p.imag + t) % 2 != 0
            order = range(width - 1, -1, -1) if reverse else range(width)
            return bytes(1 + f for f in on), order, min(axes, key=score)

        if not t:
            start = (
                sense(0)[0] if name in ("Bw", "Rw", "Gw", "S") else bytes([4]) * width
            )
            packed = int.from_bytes(start, "little")
            exact = forced = nominal = {(0, 0, packed)}
            blind = {(0, 0)}
            boxes = [{(0, 0, ()): packed} for _ in range(3)]
            paths = {(0, 0, packed): ()}

        def drive(states, errors, override=None):
            result, flags = set(), set()
            for p, h, a in states:
                view, order, plan = sense(p)
                remaining = b
                buf = bytearray(a.to_bytes(width, "little"))
                for i in order:
                    if buf[i] != view[i] and remaining:
                        buf[i] = view[i]
                        remaining -= 1
                sent = (buf == view) if override is None else override
                flags.add(sent)
                u = plan if sent else h
                for e in errors:
                    result.add((wrap(p + u + e), u, int.from_bytes(buf, "little")))
            return result, flags

        nominal, (mask,) = drive(nominal, [0])
        exact, outcomes = drive(exact, options)
        next_paths = {}
        for state, word in paths.items():
            for e in options:
                (dest,), _ = drive([state], [e])
                candidate = word + (V.index(e),)
                if dest not in next_paths or candidate < next_paths[dest]:
                    next_paths[dest] = candidate
        paths = next_paths
        assert paths.keys() == exact
        forced, _ = drive(forced, options, mask)
        blind = {
            (wrap(p + u + e), u)
            for p, h in blind
            for u in (sense(p)[2], h)
            for e in options
        }

        @cache
        def transfer(p, a):
            view, order, _ = sense(p)
            return tuple(split(a, view, order, b))

        for depth, old in enumerate(boxes):
            merged = defaultdict(int)
            for (p, h, history), a in old.items():
                for ok, next_a in transfer(p, a):
                    u = sense(p)[2] if ok else h
                    for e in options:
                        hist = ((e,) + history)[:depth] if len(options) > 1 else history
                        merged[wrap(p + u + e), u, hist] |= next_a
            boxes[depth] = dict(merged)
            for (p, h, hist), a in merged.items():
                assert (p, h) in blind and 0 not in a.to_bytes(width, "little")
                if depth:
                    parent = boxes[depth - 1][p, h, hist[: depth - 1]]
                    assert a & parent == a
        # Replay every possible exact suffix, even when several reach the same triple.
        if t == 0:
            labelled = {(0, 0, packed, ())}
        next_labels = set()
        for p, h, a, hist in labelled:
            for e in options:
                (state,), _ = drive([(p, h, a)], [e])
                suffix = ((e,) + hist)[:2] if len(options) > 1 else hist
                next_labels.add((*state, suffix))
        labelled = next_labels
        assert {(p, h, a) for p, h, a, _ in labelled} == exact
        for p, h, a, hist in labelled:
            for d, table in enumerate(boxes):
                assert table[p, h, hist[:d]] & a == a
        yield (
            t,
            width,
            int(mask),
            int(len(outcomes) > 1),
            (exact, forced, blind, *boxes),
            paths,
        )


def key(p, h):
    return bytes((int(p.real), int(p.imag), V.index(h)))


def check_case(name, params, archive):
    examples, totals = {}, {m: defaultdict(int) for m in METHODS}
    prev = dict.fromkeys(METHODS, 1)
    rows = []
    for t, width, mask, mixed, objects, paths in replay(name, params):
        ref = {
            key(p, h) + a.to_bytes(width, "little"): bytes(w)
            for (p, h, a), w in paths.items()
        }
        pairs = {z[:3] for z in ref}
        cells = {z[:2] for z in ref}
        for method, data in zip(METHODS, objects):
            raw, boxes = [], defaultdict(set)
            if method == "blind":
                for p, h in data:
                    raw.append(key(p, h))
                    boxes[key(p, h)].add(b"\x07" * width)
                volume = 3**width * len(data)
            elif method in ("exact", "forced"):
                for p, h, tags in data:
                    a = tags.to_bytes(width, "little")
                    raw.append(key(p, h) + a)
                    boxes[key(p, h)].add(a)
                volume = len(data)
            else:
                for (p, h, hist), tags in data.items():
                    a = tags.to_bytes(width, "little")
                    raw.append(key(p, h) + bytes(map(V.index, reversed(hist))) + a)
                    boxes[key(p, h)].add(a)
                volume = sum(count(group) for group in boxes.values())
            got = {k[:2] for k in boxes}
            omitted = len(ref.keys() - set(raw)) if method == "forced" else 0
            excess = volume - len(ref) + omitted
            metrics = {
                "mixed": mixed,
                "sources": prev[method],
                "positions": len(got),
                "missing_pos": len(cells - got),
                "extra_pos": len(got - cells),
                "pairs": len(boxes),
                "missing_pair": len(pairs - boxes.keys()),
                "extra_pair": len(boxes.keys() - pairs),
                "triples": volume,
                "missing_triple": omitted,
                "extra_triple": excess,
            }
            fp = sha256(b"".join(sorted(raw))).hexdigest()
            row = dict(
                case=name,
                tick=t,
                nominal=mask,
                method=method,
                records=len(data),
                sha256=fp,
                **metrics,
            )
            if name in ("ring2", "ring3", "ring4", "grid") and method in METHODS[:4]:
                assert archive[name, str(t), method] == strings(row)
            rows.append(strings(row))
            total = totals[method]
            total["peak"] = max(total["peak"], len(data))
            prev[method] = len(data)
            for field, value in metrics.items():
                total[field] += value
            if cells - got and (method, "missing") not in examples:
                z = min(r for r in ref if r[:2] not in got)
                examples[method, "missing"] = (t, z, ref[z])
            if got - cells:
                examples.setdefault((method, "extra"), (t, min(got - cells), b""))
            if excess and (method, "phantom") not in examples:

                def phantom(boxes=boxes, ref=ref):
                    for k in sorted(boxes):
                        for box in sorted(boxes[k]):
                            options = [
                                tuple(v for v in (1, 2, 4) if v & a) for a in box
                            ]
                            for tags in product(*options):
                                z = k + bytes(tags)
                                if z not in ref:
                                    return z
                    raise AssertionError("no spurious state")

                examples[method, "phantom"] = (t, phantom(), b"")
    witnesses = [
        strings(
            {
                "case": name,
                "method": m,
                "error": e,
                "tick": t,
                "state": z.hex(),
                "word": w.hex(),
            }
        )
        for (m, e), (t, z, w) in sorted(examples.items())
    ]
    summary = [strings(dict(case=name, method=m, **totals[m])) for m in METHODS]
    return rows, summary, witnesses


def strings(row):
    return {k: str(v) for k, v in row.items()}


def read(path):
    with path.open(encoding="ascii", newline="") as f:
        data = csv.DictReader(f, strict=True)
        assert len(set(data.fieldnames)) == len(data.fieldnames)
        return list(data)


def audit(out):
    filenames = ("layers.csv", "summary.csv", "examples.csv")
    assert {p.name for p in out.iterdir()} == set(filenames), "wrong file set"
    supplied = [iter(read(out / name)) for name in filenames]
    base = Path(__file__).resolve().parents[3] / "study/volume_results/v51/layers.csv"
    archive = {(r["case"], r["tick"], r["method"]): r for r in read(base)}
    assert len(archive) == 304
    for name, params in CASES.items():
        rebuilt = check_case(name, params, archive)
        for source, rows, file in zip(supplied, rebuilt, filenames):
            for expected in rows:
                actual = next(source, None)
                assert actual == expected, (file, name, expected, actual)
        print(name, params[4], "layers verified", flush=True)
    assert all(next(source, None) is None for source in supplied), "trailing evidence"


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("usage: python audit.py DIRECTORY (assertions required)")
    audit(Path(sys.argv[1]))
