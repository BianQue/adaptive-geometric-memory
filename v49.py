"""Externally recorded depth input, controlled replay clock and simulated tracking."""

import csv
import sys
from pathlib import Path

import numpy as np

from depth_stream import TUM, read_movie
from v37 import save


def run(out):
    import torch

    from v44 import episode, solver, train, weights

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    opt = solver(Path("upstream/feedforward/mekf.py"))
    net = train()
    assert np.array_equal(
        weights(net), np.load("volume_results/v44/steps.npz")["prior"]
    )
    with Path("volume_results/motion_blocks/inputs.csv").open() as f:
        hashes = {r["scene"]: r["archive"] for r in csv.DictReader(f)}
    records = []
    summary = []
    effects = []
    for scene in TUM:
        frames, keys, meta = read_movie(scene, limit=2000)
        assert meta[0]["archive"] == hashes[scene]
        if keys[-1] - keys[0] < 18300000:
            print("insufficient duration", scene)
            continue
        del frames
        raw = measure(scene, keys)
        ticks = np.arange(144)
        gains = []
        for case, rate in [("sham", 100000), ("slow", 50000), ("fast", 150000)]:
            request = (
                keys[0]
                + np.minimum(ticks, 63) * 100000
                + np.maximum(ticks - 63, 0) * rate
            )
            idx = np.searchsorted(keys, request, side="right") - 1
            z = []
            miss = 0
            for i in idx:
                val = raw[keys[i]]
                if not val:
                    miss += 1
                z.append(val if val else z[-1])
            z = np.array(z) - z[0]
            trace, w = episode(z, net, opt)
            if case == "sham":
                pre = trace[:64]
                wp = w[:64]
            assert np.array_equal(trace[:64], pre) and np.array_equal(w[:64], wp)
            loss = 1000 * abs(trace[64:, 3, :] - z[64:, None]).mean(0)
            gains.append(loss[1] - loss[0])
            age = request - np.array(keys)[idx]
            summary.append(
                {
                    "scene": scene,
                    "case": case,
                    "span_s": (keys[-1] - keys[0]) / 1e6,
                    "missing": miss,
                    "repeats": int(sum(np.diff(idx) == 0)),
                    "max_age_ms": age.max() / 1000,
                    "continued": loss[0],
                    "frozen": loss[1],
                    "gain": gains[-1],
                }
            )
            for t, i in enumerate(idx):
                records.append(
                    {
                        "scene": scene,
                        "case": case,
                        "t": t,
                        "request": request[t],
                        "key": keys[i],
                        "next_key": keys[i + 1] if i + 1 < len(keys) else "",
                        "depth": raw[keys[i]],
                        "sensor": z[t],
                        "forecast": trace[t, 0, 0],
                        "frozen_forecast": trace[t, 0, 1],
                        "x": trace[t, 3, 0],
                        "frozen_x": trace[t, 3, 1],
                    }
                )
        effects.append(
            {
                "scene": scene,
                "sham": gains[0],
                "slow": gains[1],
                "fast": gains[2],
                "slow_interaction": gains[1] - gains[0],
                "fast_interaction": gains[2] - gains[0],
            }
        )
        print(effects[-1], flush=True)
    out.mkdir(parents=True, exist_ok=False)
    save(out / "ticks.csv", records)
    save(out / "summary.csv", summary)
    save(out / "effects.csv", effects)


def measure(scene, keys):
    import io
    import tarfile
    from decimal import Decimal

    from PIL import Image

    values = {}
    with tarfile.open(Path("data/motion") / (scene + ".tgz"), mode="r|*") as src:
        for p in src:
            if "/depth/" not in p.name or not p.name.endswith(".png"):
                continue
            key = int(Decimal(Path(p.name).stem) * 1000000)
            a = np.asarray(Image.open(io.BytesIO(src.extractfile(p).read())))[
                200:280, 280:360
            ]
            a = a[a > 0]
            values[key] = np.median(a) / 5000 if len(a) else 0
    assert values[keys[0]] > 0
    return values


def audit(out):
    from v44_audit import predict

    with (out / "ticks.csv").open() as f:
        rows = list(csv.DictReader(f))
    with (out / "summary.csv").open() as f:
        summary = list(csv.DictReader(f))
    assert len(rows) == 1728 and len(summary) == 12
    prior = np.load("volume_results/v44/steps.npz")["prior"].astype(float)
    for j, r in enumerate(summary):
        trace = rows[j * 144 : (j + 1) * 144]
        origin = int(trace[0]["key"])
        state = prior.copy()
        cov = [np.eye(n) * 0.01 for n in (64, 8, 8, 1)]
        z = []
        x = v = a = np.zeros(2)
        loss = []
        for t, row in enumerate(trace):
            time = (
                origin
                + t * 100000
                + max(0, t - 63) * {"sham": 0, "slow": -50000, "fast": 50000}[r["case"]]
            )
            assert (
                int(row["key"]) <= time < int(row["next_key"])
                and int(row["request"]) == time
                and row["scene"] == r["scene"]
                and row["case"] == r["case"]
            )
            val = float(row["depth"])
            z.append(val - float(trace[0]["depth"]) if val else z[-1])
            assert z[-1] == float(row["sensor"])
            if t == 64:
                frozen = state.copy()
            if t >= 11:
                y, blocks = predict(state, np.array(z[-12:-4]))
                changes = []
                for k, h in enumerate(blocks):
                    p = cov[k]
                    gain = p @ h / (0.995 + h @ p @ h)
                    changes.append(0.25 * (z[-1] - y) * gain)
                    cov[k] = (p - np.outer(gain, h @ p) + 1e-5 * np.eye(len(h))) / 0.995
                changes[0] = changes[0].reshape(8, 8).T.ravel()
                state += np.concatenate(changes)
            f = np.array([float(row["forecast"]), float(row["frozen_forecast"])])
            expected = (
                np.clip(
                    [predict(w, np.array(z[-8:]))[0] for w in (state, frozen)],
                    -1.5,
                    1.5,
                )
                if t >= 64
                else z[-1]
            )
            assert abs(expected - f).max() < 2e-5
            a = 0.65 * a + 0.35 * np.clip(12 * (f - x) - 5 * v, -4, 4)
            v = v + a / 10
            x = x + v / 10
            assert abs(x - [float(row["x"]), float(row["frozen_x"])]).max() < 1e-9
            if t >= 64:
                loss.append(abs(x - z[-1]))
        assert (
            abs(
                np.mean(loss, axis=0) * 1000
                - [float(r["continued"]), float(r["frozen"])]
            ).max()
            < 1e-8
        )
    print("Reconstructed 1728 pairs of clock selections, predictions and cart states")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    out = Path(sys.argv[1])
    if "--audit" not in sys.argv:
        run(out)
    audit(out)
