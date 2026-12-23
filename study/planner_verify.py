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
import planner_external
import planner_follow
import planner_price
import planner_run as runner
import planner_runtime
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
    audit.run(tmp, source=tmp)
    planner_follow.run(tmp / "follow", 1)
    planner_price.run(tmp / "price", tmp)
    planner_runtime.run(tmp / "runtime", 1)
    planner_external.run(tmp / "external", 1)
    derived = tmp.parent / (tmp.name + "-summary")
    for name, reps, windows in [
        ("", 9, 12),
        ("follow", 7, 12),
        ("price", 1, 11),
        ("runtime", 7, 11),
        ("external", 7, 11),
    ]:
        ref = runner.OUT / name
        with (ref / "runs.csv").open() as f:
            rows = list(csv.DictReader(f))
        assert {r["rep"] for r in rows} == {str(i + 1) for i in range(reps)}
        keys = {
            (r["site"], r["first"], r["planner"], r["mode"], r["rep"]) for r in rows
        }
        assert len(keys) == len(rows) and all(int(r["ns"]) > 0 for r in rows)
        if name != "price":
            (derived / name).mkdir(exist_ok=True, parents=True)
            runner.summarize(rows, derived / name, windows)
            assert (derived / name / "summary.csv").read_bytes() == (
                ref / "summary.csv"
            ).read_bytes()
    audit.ratios(derived, derived)
    assert (derived / "ratios.csv").read_bytes() == (
        runner.OUT / "ratios.csv"
    ).read_bytes()
    assert {p.relative_to(tmp) for p in tmp.rglob("*.csv")} == {
        p.relative_to(runner.OUT) for p in runner.OUT.rglob("*.csv")
    }
    report = {}
    for p in sorted(tmp.rglob("*.csv")):
        key = p.relative_to(tmp).as_posix()
        r = runner.OUT / key
        if p.name == "ratios.csv":
            report[key] = hashlib.sha256(r.read_bytes()).hexdigest()
            continue
        if p.name == "runs.csv":
            omit = {"ns", "rep"}
            a = fields(p, omit)
            b = fields(r, omit)
            reps = {".": 9, "follow": 7, "runtime": 7, "external": 7, "price": 1}[
                str(p.parent.relative_to(tmp))
            ]
            assert sorted(a * reps) == b and len(set(a)) == len(a), key
        elif p.name in ["profile.csv", "summary.csv"]:
            omit = {"median_ms", "min_ms", "max_ms", "update_ns", "search_ns"}
            assert fields(p, omit) == fields(r, omit), key
        else:
            assert p.read_bytes() == r.read_bytes(), key
        report[key] = hashlib.sha256(r.read_bytes()).hexdigest()
    print("verified", len(report), tmp)
    manifest = {
        "scope": "Same host, fresh outputs. Original reference digests; one fresh pass versus every original repetition excluding elapsed times. Original timing summaries and ratios rebuilt separately from unique archived pass keys.",
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "rust": subprocess.check_output(["rustc", "-V"], text=True).strip(),
        "checked": report,
    }
    (tmp / "verification.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    verify()
