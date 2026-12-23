"""Retrospective loss on the actual requested profile and tolerance exceedances."""

import csv
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

from sector_test import HASH, ROOT, SITES, blocks
from v37 import save
from v42 import ARMS, PRIORITY, PROFILE


def regret(out):
    with Path("volume_results/v42/windows.csv").open() as f:
        ref = {
            (
                r["site"],
                int(r["window"]),
                int(r["phase"]),
                r["policy"],
                int(r["width"]),
            ): r
            for r in csv.DictReader(f)
        }
    raw = []
    summary = []
    p = ROOT / "2dslam.zip"
    assert hashlib.sha256(p.read_bytes()).hexdigest() == HASH["2dslam"]
    with zipfile.ZipFile(p) as src:
        for site in SITES:
            scans = blocks(
                [
                    r["range_readings"]
                    for r in json.loads(src.read(site + "/test.json"))["scans"]
                ]
            )
            rank = list(range(32))
            for win in range(len(scans) // 16):
                order = rank[::-1] if win % 2 else rank
                for phase in range(4):
                    for mode, w in ARMS:
                        known = {}
                        view = {}
                        held = -1
                        sent = diff = 0
                        for t, row in enumerate(scans[16 * win : 16 * win + 16]):
                            cap = (6, 9, 7, 10)[(t + phase) % 4]
                            ids = (
                                rank
                                if t == 0 or mode == "local"
                                else [order[j % 32] for j in range((t - 1) * w, t * w)]
                            )
                            view.update({i: int(row[i]) for i in ids})
                            dirty = [i for i in rank if known.get(i) != view[i]]
                            ontime = mode == "local" or len(dirty) <= cap
                            if ontime or mode == "commit":
                                known.update({i: view[i] for i in dirty[:cap]})
                            fresh = {
                                int(i): int(np.clip(int(row[i]) - 4, 0, 60))
                                for i in PRIORITY
                            }
                            fresh[-1] = 0
                            lengths = (
                                (PROFILE[row[PRIORITY], :60] == 25).cumprod(1).sum(1)
                            )
                            assert list(fresh.values())[:-1] == lengths.tolist()
                            best = max(fresh.values())
                            choice = max(fresh, key=fresh.get) if best else -1
                            if ontime:
                                opt = max(PRIORITY, key=lambda i: min(view[i], 64))
                                held = int(opt) if view[opt] > 4 else -1
                            loss = best - fresh[held]
                            assert loss >= 0
                            sent += int(ontime and choice != held)
                            diff += int(choice != held)
                            raw.append(
                                {
                                    "site": site,
                                    "window": win,
                                    "phase": phase,
                                    "mode": mode,
                                    "width": w,
                                    "tick": t,
                                    "sent": int(ontime),
                                    "fresh": choice,
                                    "issued": held,
                                    "best": best,
                                    "achieved": fresh[held],
                                    "loss_bins": loss,
                                }
                            )
                        key = ref[site, win, phase, mode, w]
                        assert (sent, diff) == (
                            int(key["delivered_diff"]),
                            int(key["issued_diff"]),
                        )
    for mode, w in ARMS:
        for label in ("all", "sent", "miss"):
            g = [
                r
                for r in raw
                if r["mode"] == mode
                and r["width"] == w
                and (label == "all" or r["sent"] == (label == "sent"))
            ]
            if not g:
                continue
            x = np.array([r["loss_bins"] for r in g])
            different = sum(r["issued"] != r["fresh"] for r in g)
            summary.append(
                {
                    "mode": mode,
                    "width": w,
                    "sample": label,
                    "n": len(g),
                    "differ": different,
                    "tie_changes": different - int(sum(x > 0)),
                    "positive": int(sum(x > 0)),
                    "one_bin": int(sum(x == 1)),
                    "ge_10": int(sum(x >= 10)),
                    "mean_cm": 5 * x.mean(),
                    "median_cm": 5 * np.median(x),
                    "p95_cm": 5 * np.percentile(x, 95),
                    "stop": sum(r["issued"] == -1 for r in g),
                }
            )
    save(out / "commands.csv", raw)
    save(out / "regret.csv", summary)


def tolerances(out):
    rows = []
    tests = []
    with Path("volume_results/v46/blocks.csv").open() as f:
        reference = list(csv.DictReader(f))
    for b in range(8):
        with np.load(f"volume_results/v46/block{b}.npz", allow_pickle=False) as a:
            for c, case in enumerate(("sham", "slow", "fast")):
                from v44_audit import series

                truth = np.stack(
                    [series(461000 + b * 100 + j, c)[0] for j in range(32)]
                )
                error = abs(a[case + "_trace"][:, 64:, 3] - truth[:, 64:, None]) * 1000
                gain = np.mean(error[:, :, 1] - error[:, :, 0])
                assert abs(gain - float(reference[b][case])) < 1e-8
                for limit in (50, 100, 200):
                    cont, frozen = (error > limit).sum(axis=(0, 1))
                    rows.append(
                        {
                            "block": b,
                            "case": case,
                            "limit": limit,
                            "n": 4096,
                            "continued": cont,
                            "frozen": frozen,
                            "gain_pp": 100 * (frozen - cont) / 4096,
                            "mae_gain_mm": gain,
                        }
                    )
    for case in ("sham", "slow", "fast"):
        for threshold in (50, 100, 200):
            g = [
                row for row in rows if row["case"] == case and row["limit"] == threshold
            ]
            assert len(g) == 8
            tests.append(
                {
                    "case": case,
                    "limit": threshold,
                    "total": 32768,
                    "continued_pct": 100 * sum(r["continued"] for r in g) / 32768,
                    "frozen_pct": 100 * sum(r["frozen"] for r in g) / 32768,
                    "gain_pp": np.mean([r["gain_pp"] for r in g]),
                    "improved_blocks": sum(r["gain_pp"] > 0 for r in g),
                    **{
                        f"mae_ge_{m}": sum(r["mae_gain_mm"] >= m for r in g)
                        for m in (1, 2, 5, 10)
                    },
                }
            )
    save(out / "tolerance_blocks.csv", rows)
    save(out / "tolerance.csv", tests)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    tolerances(out)
    regret(out)
