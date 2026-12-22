import csv
import hashlib
import json
import platform
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import scipy

import planner_audit as audit
import planner_follow
import planner_price
import planner_run as runner
from planner_data import SITES, prepare


def fields(p, omit):
    with p.open() as f:
        return sorted(
            tuple((k, v) for k, v in r.items() if k not in omit)
            for r in csv.DictReader(f)
        )


def verify():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    Path("rerun").mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="plans-", dir="rerun"))
    for s in SITES:
        prepare(s)
    runner.summarize(runner.measure(tmp, 1), tmp)
    audit.run(tmp)
    planner_follow.run(tmp / "follow", 1)
    planner_price.run(tmp / "price")
    report = {}
    for p in sorted(tmp.rglob("*.csv")):
        key = p.relative_to(tmp).as_posix()
        r = runner.OUT / key
        if p.name == "ratios.csv":
            assert p.read_bytes() == r.read_bytes()
            continue
        if p.name == "runs.csv":
            omit = {"ns", "rep"}
            a = fields(p, omit)
            b = fields(r, omit)
            assert set(a) == set(b) and len(set(a)) == len(a), key
        elif p.name in ["profile.csv", "summary.csv"]:
            omit = {"median_ms", "min_ms", "max_ms", "update_ns", "search_ns"}
            assert fields(p, omit) == fields(r, omit), key
        else:
            assert p.read_bytes() == r.read_bytes(), key
        report[key] = hashlib.sha256(r.read_bytes()).hexdigest()
    print("verified", len(report), tmp)
    manifest = {
        "scope": "Same host, fresh outputs. Original reference digests; comparisons ignore times and repeated timing passes. Ratios derived separately from archived raw runs.",
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "rust": subprocess.check_output(["rustc", "-V"], text=True).strip(),
        "checked": report,
    }
    (tmp / "verification.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    verify()
