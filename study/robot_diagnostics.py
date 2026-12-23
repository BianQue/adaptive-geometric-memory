import collections
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from robot_analysis import D, write


def run(out):
    records = []
    for i in range(1, 151):
        p = D / f"episode_{i:06d}.parquet"
        if not p.exists():
            continue
        a = pq.read_table(p)

        def c(k):
            return np.asarray(a[k].to_pylist())

        n = c("observation.state.wrench_chunk_valid_len")
        w = c("observation.state.wrench_raw_chunk").astype(float)
        assert np.all(n > 0)
        v = (w * (np.arange(w.shape[1])[None, :, None] < n[:, None, None])).sum(1) / n[
            :, None
        ]
        features = np.linalg.norm(np.diff(v[:, :3], axis=0), axis=1)
        peak = int(features.argmax()) + 1
        interaction = c("interaction_label")
        frame = c("frame_label")
        t = c("timestamp_us")
        start = int(np.argmax(interaction != 0)) if np.any(interaction != 0) else -1
        anomaly = int(np.argmax(frame == 0)) if np.any(frame == 0) else -1
        records.append(
            dict(
                id=i,
                failure=int(c("episode_label")[0] == 0),
                start=int(t[0]),
                end=int(t[-1]),
                peak=peak,
                peak_fraction=peak / (len(n) - 1),
                interaction_at_peak=int(interaction[peak]),
                first_interaction=start,
                first_anomaly=anomaly,
                peak_before_anomaly=int(0 < peak < anomaly),
                leading_30_anomaly=int(0 in frame[:30]),
                mean_abs=float(np.mean(np.linalg.norm(v[:, :3], axis=1))),
                max_force=float(features.max()),
                dt_us=int(np.median(np.diff(t))),
            )
        )
    write(out / "cria_diagnostics.csv", records)
    for k in [0, 1]:
        s = [r for r in records if r["failure"] == k]
        print(
            "failure",
            k,
            "n",
            len(s),
            "median max/peak_fraction",
            np.median([r["max_force"] for r in s]),
            np.median([r["peak_fraction"] for r in s]),
            "at interaction",
            collections.Counter(t["interaction_at_peak"] for t in s),
            "peak before anomaly",
            sum(t["peak_before_anomaly"] for t in s),
            "early anomalies",
            sum(t["leading_30_anomaly"] for t in s),
            "dt",
            collections.Counter(t["dt_us"] for t in s).most_common(3),
        )
    print(
        "chronological label transitions",
        np.count_nonzero(
            np.diff([r["failure"] for r in sorted(records, key=lambda r: r["start"])])
        ),
    )
    print("unique episode start times", len(set(r["start"] for r in records)))


if __name__ == "__main__":
    import sys

    run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("robot_results"))
