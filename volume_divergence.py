"""Post hoc paired comparison of clock choice, first action divergence and outcomes."""

import csv
import gzip
import itertools
from pathlib import Path

from planner_run import save


def paired(root, out):
    rows = []
    totals = []
    for name, base, cases in [
        ("selection", 38000, ("matched", "speed")),
        ("unseen", 40000, ("matched", "speed", "novel", "reversed")),
    ]:
        with gzip.open(root / name / "trace.csv.gz", "rt") as f:
            pairs = itertools.groupby(
                csv.DictReader(f), lambda r: (int(r["seed"]), r["case"])
            )
            for (s, c), group in pairs:
                arms = [
                    (m, list(g))
                    for m, g in itertools.groupby(group, lambda r: r["mode"])
                ]
                assert [m for m, _ in arms] == ["ordinary", "notice", "auto"]
                a, b = arms[2][1], arms[0][1]
                first = -1
                for i, (x, y) in enumerate(zip(a, b)):
                    assert all(
                        x[k] == y[k]
                        for k in ("pos", "load", "tick", "cost0", "cost1", "pre")
                    )
                    assert int(x["tick"]) == i
                    if x["step"] != y["step"]:
                        assert x["chosen"] == "1" and y["chosen"] == "0"
                        first = i
                        break
                terminal = int(any(a[-1][k] != b[-1][k] for k in ("placed", "hit")))
                if first < 0:
                    assert len(a) == len(b) and not terminal
                rows.append(
                    {
                        "study": name,
                        "seed": s,
                        "case": c,
                        "selected": int(any(r["chosen"] == "1" for r in a)),
                        "first": first,
                        "action": int(first >= 0),
                        "terminal": terminal,
                    }
                )
        assert [(r["seed"], r["case"]) for r in rows if r["study"] == name] == list(
            itertools.product(range(base, base + 48), cases)
        )
        for c in cases:
            group = [r for r in rows if (r["study"], r["case"]) == (name, c)]
            totals.append(
                {
                    "study": name,
                    "case": c,
                    "n": len(group),
                    **{
                        k: sum(r[k] for r in group)
                        for k in ("selected", "action", "terminal")
                    },
                }
            )
    out.mkdir(exist_ok=True, parents=True)
    save(out / "pairs.csv", rows)
    save(out / "summary.csv", totals)
    return totals


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    root = Path("volume_results")
    for record in paired(root, root / "divergence"):
        print(record)
