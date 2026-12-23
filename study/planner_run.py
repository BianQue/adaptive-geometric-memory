import csv
import io
import subprocess
import sys
from pathlib import Path

import numpy as np

from planner_data import SITES

OUT = Path("planner_results")
BIN = Path("planner/target/release/streamplan")


def save(p, rows):
    with p.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def measure(out, reps=9, sites=SITES, variant=None):
    rows = []
    for site in sites:
        result = subprocess.run(
            [str(BIN) + (".exe" if sys.platform == "win32" else ""), site, str(reps)]
            + ([variant] if variant else []),
            stdout=subprocess.PIPE,
            text=True,
            check=True,
        )
        rows.extend(csv.DictReader(io.StringIO(result.stdout)))
        print("completed", site, flush=True)
    save(out / "runs.csv", rows)
    return rows


def summarize(rows, out, windows=12):
    summary = []
    for site in dict.fromkeys(r["site"] for r in rows):
        for alg in ["astar", "dijkstra"]:
            subset = [r for r in rows if r["site"] == site and r["planner"] == alg]
            for mode in sorted({r["mode"] for r in subset}):
                g = [r for r in subset if r["mode"] == mode]
                t = []
                values = []
                for rep in sorted({r["rep"] for r in g}):
                    sample = [r for r in g if r["rep"] == rep]
                    assert len(sample) == len({x["first"] for x in sample}) == windows
                    t.append(sum(int(r["ns"]) for r in sample) / 1e6)
                    values.append(
                        {k: sum(int(r[k]) for r in sample) for k in list(g[0])[6:]}
                    )
                assert all(a == values[0] for a in values)
                summary.append(
                    {
                        "site": site,
                        "planner": alg,
                        "mode": mode,
                        "median_ms": np.median(t),
                        "min_ms": min(t),
                        "max_ms": max(t),
                        **values[0],
                    }
                )
    save(out / "summary.csv", summary)


if __name__ == "__main__":
    out = Path("rerun/planner")
    out.mkdir(parents=True, exist_ok=True)
    summarize(measure(out), out)
