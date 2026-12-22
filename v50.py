"""V50: batched V47 replay with independent weights per stream and policy."""

import hashlib
import sys
from pathlib import Path

import numpy as np
import torch

import v47
from v37 import CASES, save, target
from v44 import train, weights

ARMS = ("nearest", "freeze", "latest", "capped")
SHIFTS = ("slow", "fast", "half_slow", "half_fast")


def batch(sensor, net, replay):
    # Each parameter tensor starts with (stream, arm); no reduction over examples.
    z = torch.tensor(sensor.T, dtype=torch.float32)
    windows = z.unfold(1, 8, 1)
    n = len(z)
    row = torch.arange(n)[:, None]
    w, b, u, c = params = [
        p.detach().expand(n, 4, *p.shape).clone().requires_grad_()
        for p in net.parameters()
    ]
    opt = torch.optim.SGD(params, lr=0.001)

    def predict(inputs):
        h = torch.tanh((w @ inputs.unsqueeze(-1)).squeeze(-1) + b)
        return (u @ h.unsqueeze(-1)).flatten(2).squeeze(2) + c.squeeze(2)

    x = v = a = np.zeros((n, 4))
    forecast = np.empty((192, n, 4))
    position = np.empty_like(forecast)
    nearest = np.empty((n, 181), np.uint8)
    capped = np.empty((n, 128), np.uint8)
    for t in range(192):
        if t >= 11:
            query = windows[:, t - 7]
            eligible = windows[:, : t - 10]
            sims = replay.mse_sim(
                eligible.reshape(-1, 8), query.repeat_interleave(t - 10, dim=0)
            ).reshape(n, -1)
            near = torch.topk(sims, 1, dim=1).indices[:, 0] + 11
            nearest[:, t - 11] = near.numpy()
            if t < 64:
                s = near[:, None].expand(-1, 4)
            else:
                cap = torch.topk(sims[:, -12:], 1, dim=1).indices[:, 0] + t - 11
                capped[:, t - 64] = cap.numpy()
                s = torch.stack([near, near, torch.full_like(near, t), cap], dim=1)
            opt.zero_grad()
            loss = (predict(windows[row, s - 11]) - z[row, s]).square()
            if t >= 64:
                loss = loss[:, [0, 2, 3]]
            loss.sum().backward()
            opt.step()
        if t < 64:
            forecast[t] = sensor[t, :, None]
        else:
            with torch.no_grad():
                forecast[t] = predict(query[:, None, :]).clamp(-1.5, 1.5).numpy()
        a = a + 0.35 * (np.clip(12 * (forecast[t] - x) - 5 * v, -4, 4) - a)
        v = v + 0.1 * a
        x = x + 0.1 * v
        position[t] = x
    return nearest, capped, forecast, position


def reference(z, net, replay, nearest, capped, forecast):
    class Window(replay.ReplayBuffer):
        def push(self, feature, label, inp_traj, reward, task):
            super().push(feature, label, inp_traj, reward, task)
            if reward[0] >= 64:
                self.del_buffer_items(range(len(self.data) - 12))

    trace, labels = v47.episode(z, net, replay.ReplayBuffer)
    limited, selected = v47.episode(z, net, Window)
    np.testing.assert_array_equal(labels, nearest)
    np.testing.assert_array_equal(selected[:53], nearest[:53])
    np.testing.assert_array_equal(selected[53:], capped)
    err = abs(forecast - np.column_stack((trace[:, 0], limited[:, 0, 0]))).max()
    assert err < 2e-5, err
    return err


def run(out):
    src = Path(__file__).parent / "upstream/feedforward/replay.py"
    assert hashlib.sha256(src.read_bytes()).hexdigest() == v47.SHA
    from upstream.feedforward import replay

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    CASES.update(half_slow=(4, 2.5), half_fast=(12, 4))
    out.mkdir(parents=True, exist_ok=False)
    archive = {"priors": []}
    rows, checks = [], []
    for block in range(20):
        net = train(50001 + block, 500000 + 100 * block)
        archive["priors"].append(weights(net))
        base = 510000 + 100 * block
        seeds = range(base, base + 64)
        for case in ("sham", *SHIFTS):
            truth, sensor = target(seeds, case)
            nearest, capped, forecast, position = batch(sensor, net, replay)
            if case == "sham":
                prefix = sensor[:64], nearest[:, :53], position[:64]
            for before, current in zip(
                prefix, (sensor[:64], nearest[:, :53], position[:64])
            ):
                np.testing.assert_array_equal(before, current)
            err = reference(
                sensor[:, 0], net, replay, nearest[0], capped[0], forecast[:, 0]
            )
            checks.append(
                {
                    "block": block,
                    "case": case,
                    "seed": base,
                    "max_forecast_error_m": err,
                }
            )
            archive.setdefault(case + "_nearest", []).append(nearest)
            archive.setdefault(case + "_capped", []).append(capped)
            losses = 1000 * abs(position[64:] - truth[64:, :, None]).mean(axis=0)
            assert np.isfinite(losses).all()
            for seed, loss in zip(seeds, losses):
                rows.append(
                    dict(block=block, case=case, seed=seed, **dict(zip(ARMS, loss)))
                )
        print(f"Block {block + 1}/20 passed scalar comparisons", flush=True)
    np.savez_compressed(out / "steps.npz", **archive)
    save(out / "episodes.csv", rows)
    save(out / "reference.csv", checks)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(Path(sys.argv[1]))
