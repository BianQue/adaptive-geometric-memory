"""Evaluate upstream feature-similarity replay with known label arrival times."""

import copy
import hashlib
import importlib.util
import sys
from pathlib import Path

import numpy as np

from v37 import CASES, save, target
from v41 import analyse

SHA = "899f07641b25a4de145405b517712422c0d1921d2352f9d2716ec4dad03a9435"


def episode(z, prior, buffer):
    import torch

    model = copy.deepcopy(prior)
    opt = torch.optim.SGD(model.parameters(), lr=0.001)
    memory = buffer(max_size=1000, delay=1)
    readings = torch.tensor(z, dtype=torch.float32)
    archive = []
    chosen = []
    a = v = x = np.zeros(3)

    def fit(net, optimizer, inputs, labels):
        optimizer.zero_grad()
        torch.nn.functional.mse_loss(net(inputs), labels).backward()
        optimizer.step()

    for t in range(192):
        if t == 64:
            frozen = copy.deepcopy(model)
            recent = copy.deepcopy(model)
            recent_opt = torch.optim.SGD(recent.parameters(), lr=0.001)
        if t >= 11:
            inp = readings[t - 11 : t - 3].reshape(1, 8)
            label = readings[t].reshape(1, 1)
            query = readings[t - 7 : t + 1].reshape(1, 8)
            memory.push(inp, label, inp, [t], 0)
            _, y, example, ids = memory.get_sample(size=1, current_feature=query)
            chosen.append(ids[0])
            fit(model, opt, example, y)
            if t >= 64:
                fit(recent, recent_opt, inp, label)
        if t < 64:
            f = np.full(3, z[t])
        else:
            with torch.no_grad():
                f = np.clip(
                    [w(query).item() for w in (model, frozen, recent)], -1.5, 1.5
                )
        a = a + 0.35 * (np.clip(12 * (f - x) - 5 * v, -4, 4) - a)
        v = v + 0.1 * a
        x = x + 0.1 * v
        archive.append(np.stack([f, x]))
    return np.stack(archive), np.array(chosen, dtype=np.int16)


def run(out, src):
    import torch

    from v44 import train, weights

    if hashlib.sha256(src.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong replay revision")
    spec = importlib.util.spec_from_file_location("replay", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    np.random.seed(47001)
    net = train(47001, 470000)
    archive = {"prior": weights(net)}
    rows = []
    use = []
    seeds = range(471000, 471096)
    for case in CASES:
        truth, sensor = target(seeds, case)
        trace, chosen = map(
            np.stack, zip(*(episode(z, net, mod.ReplayBuffer) for z in sensor.T))
        )
        archive[case + "_trace"] = trace
        archive[case + "_label"] = chosen
        assert np.array_equal(
            archive["sham_trace"][:, :64], trace[:, :64]
        ) and np.array_equal(chosen[:, :53], archive["sham_label"][:, :53])
        losses = 1000 * abs(trace[:, 64:, 1, :] - truth.T[:, 64:, None]).mean(axis=1)
        lag = np.arange(64, 192) - chosen[:, 53:]
        assert lag.min() >= 0
        use.append(
            {
                "case": case,
                "queries": lag.size,
                "same_as_recent": int((lag == 0).sum()),
                "pre_switch": int((chosen[:, 53:] < 64).sum()),
                "median_lag": np.median(lag),
                "max_lag": lag.max(),
            }
        )
        for seed, (near, frozen, recent) in zip(seeds, losses):
            for name, base in [("freeze", frozen), ("recent", recent)]:
                rows.append(
                    {
                        "family": name,
                        "case": case,
                        "seed": seed,
                        "continued_mm": near,
                        "frozen_mm": base,
                    }
                )
    out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(out / "steps.npz", **archive)
    save(out / "episodes.csv", rows)
    save(out / "retrieval.csv", use)
    analyse(out / "episodes.csv", out / "scale")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(*map(Path, sys.argv[1:]))
