"""Post-lock falsifiers for the finite-state theorem. No benchmark cases here."""

from itertools import product

from run import layers, sensor, service


def separation(k):
    # After a binary initial disturbance, the two positions observe opposite views.
    # The first opportunity after that writes the view and overwrites the position.
    # More opportunities change only the position. A deterministic reset handles k=0.
    groups = {d: {} for d in (k, k + 1)}
    for word in product((0, 1), repeat=k + 1):
        view = bytes((1 + word[0], 2 - word[0]))
        ((sent, tags),) = service(bytes([4, 4]), view, range(2), 2)
        assert sent
        for e in word[2:]:
            (outcome,) = service(tags, bytes([1, 1]), range(2), 0)
            assert outcome == (False, tags)
        for d, boxes in groups.items():
            key = (word[-1] if k else 0, word[-d:] if d else ())
            previous = boxes.get(key, bytes(2))
            boxes[key] = bytes(a | b for a, b in zip(previous, tags))
    for d, boxes in groups.items():
        positions = {
            int(ok)
            for box in boxes.values()
            for ok, _ in service(box, bytes([1, 1]), range(2), 0)
        }
        assert positions == ({0, 1} if d == k else {0})


def check_transfer(n):
    # Independent concrete enumeration, all nonempty domains per slot.
    count = 0
    for box in product(range(1, 8), repeat=n):
        concrete = list(product(*[[v for v in (1, 2, 4) if v & a] for a in box]))
        for view in map(bytes, product((1, 2), repeat=n)):
            for b in range(n + 1):
                expected = {}
                for tags in concrete:
                    result = bytearray(tags)
                    left = b
                    for i, v in enumerate(view):
                        if left and result[i] != v:
                            result[i] = v
                            left -= 1
                    hull = expected.setdefault(result == view, bytearray(n))
                    for i, v in enumerate(result):
                        hull[i] |= v
                assert dict(service(bytes(box), view, range(n), b)) == expected
                count += 1
    return count


def check_examples():
    for tick, mask, _, exact, forced, _, _ in layers("Rw"):
        word = bytes([3, 0, 3, 0, 3, 0][: tick + 1])
        (k,) = [k for (k, _), w in exact.items() if w == word]
        assert k[0] == (0, 1, 1, 2, 2, 1)[tick]
        if tick == 5:
            assert (
                not mask
                and k[2] == 3
                and {p[0] for p, _ in forced} == set(range(3, 10))
            )
            break
    for tick, _, _, exact, _, _, groups in layers("Bw"):
        if tick == 12:
            assert {p[0] for p, _ in exact} == set(range(23))
            view, order, plan = sensor(23, 13, 0, 0)
            assert plan == 1 and "".join(str(v - 1) for v in view) == "10011100100"
            box = groups[2][(0, 0, 3), bytes([0, 1])]
            assert box == bytes([3] * 6 + [1, 2, 1, 1, 2])
            assert dict(service(box, view, order, 3))[True] == view
            assert sorted(
                sum(a != b for a, b in zip(tags, view))
                for k, tags in exact
                if k == (0, 0, 3)
            ) == [5, 7]
        if tick == 13:
            assert {p[0] for p, _ in exact} == set(range(23)) - {1}
            assert {p[0] for p, _ in groups[2]} == set(range(23))
            break


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    check_examples()
    print("Rw and Bw witnesses verified")
    for depth in range(9):
        separation(depth)
    print("strict separation at depths 0 through 8")
    print(sum(check_transfer(n) for n in range(1, 5)), "conditional hulls checked")
