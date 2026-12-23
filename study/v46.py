"""Independent repetitions of the complete train/test procedure, including new priors."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from v37 import CASES, save, target


def block(b, src, out):
    import torch

    from v44 import episode, solver, train, weights

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    opt = solver(src)
    net = train(46001 + b, 460000 + 100 * b)
    base = 461000 + 100 * b
    seeds = range(base, base + 32)
    archive = {"prior": weights(net)}
    records = []
    for case in CASES:
        truth, sensor = target(seeds, case)
        trace, params = map(np.stack, zip(*(episode(z, net, opt) for z in sensor.T)))
        archive[case + "_trace"] = trace
        archive[case + "_weights"] = params
        assert np.array_equal(
            trace[:, :64], archive["sham_trace"][:, :64]
        ) and np.array_equal(params[:, :64], archive["sham_weights"][:, :64])
        loss = 1000 * abs(trace[:, 64:, 3] - truth.T[:, 64:, None]).mean(axis=1)
        assert np.isfinite(loss).all()
        for seed, (c, f) in zip(seeds, loss):
            records.append(
                {
                    "block": b,
                    "case": case,
                    "seed": seed,
                    "continued_mm": c,
                    "frozen_mm": f,
                }
            )
    np.savez_compressed(out / f"block{b}.npz", **archive)
    return records


def aggregate(rows):
    results = []
    for b in range(8):
        groups = {}
        for case in CASES:
            data = [r for r in rows if int(r["block"]) == b and r["case"] == case]
            assert len(data) == 32
            groups[case] = np.mean(
                [float(r["frozen_mm"]) - float(r["continued_mm"]) for r in data]
            )
        results.append(
            {
                "block": b,
                **groups,
                **{
                    k + "_interaction": groups[k] - groups["sham"]
                    for k in ("slow", "fast")
                },
            }
        )
    stats = []
    for k in ("slow", "fast", "slow_interaction", "fast_interaction"):
        values = [r[k] for r in results]
        wins = sum(v > 0 for v in values)
        p = binomtest(wins, 8, 0.5, alternative="greater").pvalue
        stats.append(
            {
                "contrast": k,
                "positive": wins,
                "p": p,
                "pass": int(p <= 0.05 / 4),
                "mean": np.mean(values),
                "minimum": min(values),
                "maximum": max(values),
            }
        )
    return results, stats


def audit(out):
    from v44_audit import check

    with (out / "episodes.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 768
    for b in range(8):
        check(out, b)
    for file, table in zip(("blocks", "tests"), aggregate(rows)):
        with (out / (file + ".csv")).open() as f:
            assert list(csv.DictReader(f)) == [
                {k: str(v) for k, v in r.items()} for r in table
            ]


def run(out, src):
    out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(block, b, src, out) for b in range(8)]
        rows = [r for j in jobs for r in j.result()]
    blocks, tests = aggregate(rows)
    save(out / "episodes.csv", rows)
    save(out / "blocks.csv", blocks)
    save(out / "tests.csv", tests)
    print(tests, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    if len(sys.argv) == 2:
        audit(Path(sys.argv[1]))
    else:
        run(*map(Path, sys.argv[1:]))
