"""Extract the release, attach inputs locally and rerun deterministic studies."""

import gzip
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from depth_stream import TUM, WASHINGTON


def digest(p):
    with gzip.open(p, "rb") if p.suffix == ".gz" else p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    Path("rerun").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="split-", dir="rerun")).resolve()
    print(work, flush=True)
    with ZipFile("geometric-memory.zip") as z:
        assert len(set(z.namelist())) == len(z.namelist())
        assert not any(
            p.endswith((".png", ".tgz", ".tar", ".dll", ".so")) for p in z.namelist()
        )
        z.extractall(work)
    for d, files, suffix in [("motion", TUM, ".tgz"), ("workload", WASHINGTON, ".tar")]:
        for name in files:
            p = Path("data") / d / (name + suffix)
            (work / p).parent.mkdir(exist_ok=True, parents=True)
            (work / p).hardlink_to(p.resolve())
    for script, key in [
        ("motion_learn", "motion_learn"),
        ("motion_prefix", "motion_prefix"),
        ("motion_blocks", "motion_blocks"),
        ("coverage_check", "coverage_check"),
        ("service_bounds", "bounds"),
    ]:
        out = work / "rerun" / key
        subprocess.run(
            [sys.executable, "-u", script + ".py", str(out)], cwd=work, check=True
        )
        original = work / "volume_results" / key
        assert {p.name for p in out.iterdir()} == {p.name for p in original.iterdir()}
        for p in out.iterdir():
            assert digest(p) == digest(original / p.name), p
        print("Exact match", key, flush=True)
    subprocess.run([sys.executable, "-u", "sensor_audit.py"], cwd=work, check=True)
    print("Release checks passed", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
