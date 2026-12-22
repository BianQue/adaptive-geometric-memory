"""Neural adaptation using the upstream solver. Pass destination and the pinned mekf.py."""

import copy
import hashlib
import importlib.util
import sys
from pathlib import Path

import numpy as np
import torch

from v37 import CASES, save, target
from v41 import analyse

SHA = "266a4dece1fd6506302af23090257b4ac706697924b4c68eebbfea30ce6d2a2a"


def solver(src):
    if hashlib.sha256(src.read_bytes()).hexdigest() != SHA:
        raise ValueError("wrong solver revision")
    spec = importlib.util.spec_from_file_location("mekf", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.NRLS_stable


def train(init=44001, train_start=440000):
    torch.manual_seed(init)
    net = torch.nn.Sequential(
        torch.nn.Linear(8, 8), torch.nn.Tanh(), torch.nn.Linear(8, 1)
    )
    z = torch.tensor(
        target(range(train_start, train_start + 16), "sham")[1].T, dtype=torch.float32
    )
    inputs = z.unfold(1, 8, 1)[:, :-4, :].reshape(-1, 8)
    labels = z[:, 11:].reshape(-1, 1)
    opt = torch.optim.Adam(net.parameters(), lr=0.01)
    for _ in range(300):
        opt.zero_grad()
        loss = (net(inputs) - labels).square().mean()
        loss.backward()
        opt.step()
    return net


def weights(net):
    return torch.nn.utils.parameters_to_vector(net.parameters()).detach().numpy().copy()


def episode(values, prior, optimizer):
    model = copy.deepcopy(prior)
    opt = optimizer(
        model.parameters(), dim_out=1, p0=0.01, eps=0.00001, lbd=0.995, lr=0.25
    )
    z = torch.tensor(values, dtype=torch.float32)
    x = np.zeros(2)
    v = np.zeros(2)
    a = np.zeros(2)
    trace = []
    theta = []
    for t in range(len(values)):
        if t == 64:
            frozen = copy.deepcopy(model)
            snapshot = weights(frozen)
        if t >= 11:
            y = model(z[t - 11 : t - 3])
            residual = (z[t] - y.detach()).reshape(1, 1)

            def closure(index, y=y, residual=residual):
                opt.zero_grad()
                y[index].backward()
                return residual

            opt.step(closure)
        theta.append(weights(model))
        if t < 64:
            f = np.full(2, values[t])
        else:
            with torch.no_grad():
                f = np.clip(
                    [m(z[t - 7 : t + 1]).item() for m in (model, frozen)], -1.5, 1.5
                )
        a = a + 0.35 * (np.clip(12 * (f - x) - 5 * v, -4, 4) - a)
        v = v + 0.1 * a
        x = x + 0.1 * v
        trace.append(np.stack([f, a, v, x]))
    assert (
        np.array_equal(snapshot, weights(frozen))
        and np.array_equal(snapshot, theta[63])
        and opt.state["step"] == len(values) - 11
    )
    return np.array(trace), np.array(theta)


def run(out, src):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    optimizer = solver(src)
    prior = train()
    print("torch", torch.__version__, flush=True)
    seeds = range(441000, 441096)
    rows = []
    archive = {"prior": weights(prior)}
    for case in CASES:
        truth, sensor = target(seeds, case)
        traces, params = map(
            np.stack, zip(*(episode(values, prior, optimizer) for values in sensor.T))
        )
        assert np.isfinite(traces).all() and np.isfinite(params).all()
        if case == "sham":
            pre = traces[:, :64]
            wp = params[:, :64]
        assert np.array_equal(pre, traces[:, :64]) and np.array_equal(
            wp, params[:, :64]
        )
        archive[case + "_trace"] = traces
        archive[case + "_weights"] = params
        loss = 1000 * abs(traces[:, 64:, 3, :] - truth.T[:, 64:, None]).mean(axis=1)
        for s, (c, f) in zip(seeds, loss):
            rows.append(
                {
                    "family": "nrls",
                    "case": case,
                    "seed": s,
                    "continued_mm": c,
                    "frozen_mm": f,
                }
            )
        print(case, loss.mean(0), flush=True)
    out.mkdir(exist_ok=False, parents=True)
    np.savez_compressed(out / "steps.npz", **archive)
    save(out / "episodes.csv", rows)
    analyse(out / "episodes.csv", out / "scale")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    run(*map(Path, sys.argv[1:]))
