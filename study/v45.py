"""Finite reachability with state-dependent observation and retained service."""

import sys
from itertools import product
from pathlib import Path

from v37 import save

START = (0, 0, (-1,) * 9)


def step(state, t, b, force):
    pos, last, tag = state
    view = tuple(
        int((pos + k) % 17 in (1, 4, 5, 9, 13, (2 * t + 3) % 17)) for k in range(-4, 5)
    )
    need = [j for j in range(9) if view[j] != tag[j]]
    built = tuple(view[j] if j in need[:b] else tag[j] for j in range(9))
    delivered = len(need) <= b if force is None else force
    turn = (1 if sum(view[5:]) <= sum(view[:4]) else -1) if delivered else last
    return (pos + turn) % 17, turn, built, delivered


def propagate(b, mask=None):
    states = {START}
    rows = []
    for t in range(16):
        shocks = (-1, 0, 1) if t % 4 == 0 else (0,)
        next_states = set()
        flags = set()
        for state in states:
            x, a, tags, d = step(state, t, b, None if mask is None else mask[t])
            flags.add(int(d))
            next_states.update(((x + e) % 17, a, tags) for e in shocks)
        states = next_states
        rows.append(({q[0] for q in states}, len(states), flags))
    return rows


def walk(b, word, mask=None):
    position = hold = 0
    known = {}
    track = []
    sent = []
    for t in range(16):
        markers = {1, 4, 5, 9, 13}
        markers.add((3 + t + t) % 17)
        local = {k: (position + k) % 17 in markers for k in range(-4, 5)}
        work = b
        for k, bit in local.items():
            if known.get(k) != bit and work:
                known[k] = bit
                work -= 1
        ready = (known == local) if mask is None else mask[t]
        if ready:
            balance = sum(local[k] - local[-k] for k in range(1, 5))
            hold = 1 if balance <= 0 else -1
        position = (position + hold + (word[t // 4] if t in {0, 4, 8, 12} else 0)) % 17
        track.append(position)
        sent.append(int(ready))
    return track, sent


def run(out):
    out.mkdir(exist_ok=False, parents=True)
    rows = []
    summary = []
    witness = []
    for b in (2, 3, 4):
        _, mask = walk(b, (0,) * 4)
        live = propagate(b)
        forced = propagate(b, mask)
        counts = [0, 0, 0]
        differ = 0
        words = list(product((-1, 0, 1), repeat=4))
        paths = [walk(b, w) for w in words]
        refs = [walk(b, w, mask) for w in words]
        for t, ((xs, n, ds), (ys, m, _)) in enumerate(zip(live, forced)):
            assert (
                xs == {p[t] for p, d in paths}
                and ys == {p[t] for p, d in refs}
                and ds == {d[t] for p, d in paths}
            )
            if xs - ys:
                i = next(i for i, (p, d) in enumerate(paths) if p[t] in xs - ys)
                witness.append(
                    {
                        "budget": b,
                        "tick": t,
                        "shocks": str(words[i]),
                        "endogenous": str(paths[i][0][: t + 1]),
                        "deliveries": str(paths[i][1][: t + 1]),
                        "forced": str(refs[i][0][: t + 1]),
                        "forced_set": str(sorted(ys)),
                    }
                )
            for i, g in enumerate((xs - ys, ys - xs, ds == {0, 1})):
                counts[i] += int(bool(g))
            rows.append(
                {
                    "budget": b,
                    "tick": t,
                    "nominal": mask[t],
                    "live_n": n,
                    "forced_n": m,
                    "live": str(sorted(xs)),
                    "forced": str(sorted(ys)),
                    "omitted": str(sorted(xs - ys)),
                    "spurious": str(sorted(ys - xs)),
                }
            )
        differ = sum(d != mask for p, d in paths)
        summary.append(
            {
                "budget": b,
                "mask_changes": differ,
                "undercount_ticks": counts[0],
                "overcount_ticks": counts[1],
                "ambiguous_ticks": counts[2],
            }
        )
    print(summary)
    save(out / "sets.csv", rows)
    save(out / "summary.csv", summary)
    if witness:
        save(out / "witness.csv", witness)
        print(witness[0])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
