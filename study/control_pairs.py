import csv
import json
import platform
import sys
from pathlib import Path
from time import perf_counter_ns as clock

import numpy as np

from depth_stream import TUM, read_movie
from planner_run import save
from service_replay import ARMS, H, decide, digest, reference, step


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(30109)
    records = []
    meta = []
    for name in TUM:
        z, time, manifest = read_movie(name, 320)
        assert len(z) == 320
        meta.extend(manifest[160:])
        ref = [reference(a <= 2000) for a in z[160:]]
        for rep in range(3):
            shadow = {(arm, c): 12880 for arm in ARMS for c in (0, 1)}
            p = 12880
            for t in range(161, 319):
                a = z[t]
                prev = z[t - 1].copy()
                prev[H] = a[H]
                remote = int(not np.array_equal(prev <= 2000, a <= 2000))
                budget = 1000 * (time[t + 1] - time[t])
                assert budget > 0
                for order, j in enumerate(rng.permutation(8).tolist()):
                    arm, c = ARMS[j // 2], j % 2
                    cache = {}
                    initial = decide(prev if c else a, arm, cache)[0]
                    start = clock()
                    field, target, work = decide(a, arm, cache)
                    ns = clock() - start
                    assert np.array_equal(field, initial) and np.array_equal(
                        field, ref[t - 160]
                    )
                    assert target == ref[t - 160].argmax()
                    assert work == 307200 * (
                        arm == "rebuild" or (arm == "whole" and c and remote)
                    )
                    late = ns > budget
                    shadow[arm, c] = step(shadow[arm, c], target, late)
                    records.append(
                        {
                            "scene": name,
                            "rep": rep,
                            "t": t,
                            "order": order,
                            "mode": arm,
                            "changed": c,
                            "remote": remote,
                            "budget": budget,
                            "ns": ns,
                            "work": work,
                            "target": target,
                            "p": p,
                            "q": step(p, target, late),
                            "shadow": shadow[arm, c],
                            "digest": digest(field),
                        }
                    )
                p = step(p, target, False)
        print(name, flush=True)
    save(out / "ticks.csv", records)
    save(out / "inputs.csv", meta)
    (out / "host.json").write_text(
        json.dumps(
            [
                platform.platform(),
                platform.processor(),
                platform.python_version(),
                np.__version__,
            ]
        )
    )
    summary(out, out)


def summary(src, out):
    with (src / "ticks.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 4 * 158 * 3 * 8
    report = []
    for name in TUM:
        for rep in range(3):
            block = [r for r in rows if r["scene"] == name and int(r["rep"]) == rep]
            assert len(block) == 158 * 8
            for m in ARMS:
                a, b = (
                    [r for r in block if r["mode"] == m and int(r["changed"]) == c]
                    for c in (0, 1)
                )
                for g in [a, b]:
                    assert [int(r["t"]) for r in g] == list(range(161, 319))
                    shadow = pos = 12880
                    for r in g:
                        late = int(r["ns"]) > int(r["budget"])
                        target = int(r["target"])
                        assert pos == int(r["p"]) and step(pos, target, late) == int(
                            r["q"]
                        )
                        pos = step(pos, target, False)
                        shadow = step(shadow, target, late)
                        assert shadow == int(r["shadow"])
                for x, y in zip(a, b, strict=True):
                    assert all(
                        x[k] == y[k]
                        for k in ("digest", "budget", "target", "p", "remote")
                    )

                def hit(r):
                    return int(r["ns"]) <= int(r["budget"])

                lost = [
                    (x, y)
                    for x, y in zip(a, b, strict=True)
                    if hit(x) and not hit(y) and int(y["remote"])
                ]
                report.append(
                    {
                        "scene": name,
                        "rep": rep,
                        "mode": m,
                        "eligible": sum(int(r["remote"]) for r in a),
                        "miss_a": sum(not hit(r) for r in a),
                        "miss_b": sum(not hit(r) for r in b),
                        "lost": len(lost),
                        "action": sum(x["q"] != y["q"] for x, y in lost),
                        "fixed_a": sum(int(r["ns"]) > 33333333 for r in a),
                        "fixed_b": sum(int(r["ns"]) > 33333333 for r in b),
                        "median_a": np.median([int(r["ns"]) for r in a]),
                        "median_b": np.median([int(r["ns"]) for r in b]),
                    }
                )
    save(out / "summary.csv", report)
    for r in report:
        if r["mode"] == "whole":
            print(r, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
