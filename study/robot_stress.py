from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from robot_analysis import D, auc, write


def stress(out):
    import csv

    ur = list(csv.DictReader((out / "ur.csv").open()))
    rows = []
    for group in ("all", "executed"):
        sub = [r for r in ur if group == "all" or r["grasp_recorded"] == "1"]
        for m in ("holes", "gmcnet"):
            v = np.array([float(r[m]) for r in sub])
            y = np.array([int(r["failure"]) for r in sub])
            o = np.array([r["object"] for r in sub])
            uni, g = np.unique(o, return_inverse=True)
            p = np.where(y == 1)[0]
            n = np.where(y == 0)[0]
            dif = v[p, None] - v[None, n]
            con = (dif > 0) + 0.5 * (dif == 0)
            rng = np.random.default_rng(4578539)
            weights = rng.multinomial(len(uni), np.full(len(uni), 1 / len(uni)), 10000)
            a = weights[:, g[p]]
            b = weights[:, g[n]]
            denom = a.sum(1) * b.sum(1)
            ok = denom > 0
            z = np.einsum("ij,ij->i", a @ con, b)[ok] / denom[ok]
            same = o[p, None] == o[None, n]
            method = np.array([r["method"] for r in sub])
            mode = np.array([r["mode"] for r in sub])
            matched = (
                same
                & (method[p, None] == method[None, n])
                & (mode[p, None] == mode[None, n])
            )
            lo, hi = np.quantile(z, [0.025, 0.975])
            rows.append(
                dict(
                    population=group,
                    score=m,
                    n=len(y),
                    objects=len(uni),
                    auc=con.mean(),
                    valid=int(ok.sum()),
                    low=lo,
                    high=hi,
                    matched_pairs=int(matched.sum()),
                    matched_auc=con[matched].mean() if matched.any() else "",
                )
            )
    write(out / "ur_cluster.csv", rows)
    strata = []
    trials = []
    for i in range(1, 151):
        a = pq.read_table(D / f"episode_{i:06d}.parquet")

        def col(k):
            return np.asarray(a[k].to_pylist())

        source = np.unique(col("source_id"))
        assert len(source) == 1
        w = col("observation.state.wrench_raw_chunk")
        n = col("observation.state.wrench_chunk_valid_len")
        assert (n > 0).all()
        x = (w * (np.arange(w.shape[1])[None, :, None] < n[:, None, None])).sum(1) / n[
            :, None
        ]
        f = np.linalg.norm(np.diff(x[:, :3], axis=0), axis=1)
        j = int(f.argmax() + 1)
        trials.append(
            dict(
                source=int(source[0]),
                time=int(col("timestamp_us")[0]),
                early_id=-i,
                failure=int(col("episode_label")[0] == 0),
                force=f.max(),
                first30=f[:29].max(),
                firsthalf=f[: len(f) // 2].max(),
                interaction=int(col("interaction_label")[j]),
            )
        )
    for src in ["all"] + sorted(set(t["source"] for t in trials)):
        sub = [t for t in trials if src == "all" or t["source"] == src]
        for r in auc(
            sub, "failure", ["force", "first30", "firsthalf", "time", "early_id"]
        ):
            strata.append(dict(source=src, **r))
        print("CRIA", src, "failed", sum(t["failure"] for t in sub), "of", len(sub))
    write(out / "cria_strata.csv", strata)
    print((out / "ur_cluster.csv").read_text(), (out / "cria_strata.csv").read_text())


if __name__ == "__main__":
    import sys

    stress(Path(sys.argv[1] if len(sys.argv) > 1 else "robot_results"))
