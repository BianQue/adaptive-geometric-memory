import argparse
import hashlib
import json
import platform
import tempfile
from pathlib import Path

import numpy as np

import precision
import support
import workload_objects
import workload_plot
import workload_run
from workload_checks import exhaustive


def verify(jobs):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    Path("rerun").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="cut-", dir="rerun"))
    exhaustive()
    workload_run.run(out, jobs)
    precision.run(out, jobs)
    support.run(out, jobs)
    workload_objects.run(out)
    workload_plot.report(out)
    checks = {}
    for p in sorted(out.iterdir()):
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        assert (
            h
            == hashlib.sha256(
                (Path("workload_results") / p.name).read_bytes()
            ).hexdigest()
        ), p.name
        checks[p.name] = h
    assert len(checks) == 14
    report = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scope": "same host, new output folder; timing excluded",
        "matches": checks,
    }
    (out / "verification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    print("verified", out, len(checks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=4)
    verify(parser.parse_args().jobs)
