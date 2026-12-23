"""Extract V34–40, rebuild deterministic artifacts and verify original host measurements."""

import csv
import gzip
import hashlib
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import numpy as np


def digest(p):
    with gzip.open(p, "rb") if p.suffix == ".gz" else p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def main():
    Path("rerun").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="revision-", dir="rerun")).resolve()
    with ZipFile("geometric-memory.zip") as z:
        names = z.namelist()
        assert len(set(names)) == len(names) and z.testzip() is None
        assert {n for n in names if n.endswith(".npz")} == {
            "volume_results/v37/steps.npz",
            "volume_results/v44/steps.npz",
            "volume_results/v47/steps.npz",
            "volume_results/v50/steps.npz",
            *(p.as_posix() for p in Path("volume_results/v52").glob("*.npz")),
            *(f"volume_results/v46/block{i}.npz" for i in range(8)),
        }
        assert not any(
            n.endswith((".png", ".tgz", ".tar", ".dll", ".so", ".zip")) for n in names
        )
        for n in names:
            assert z.read(n) == Path(n).read_bytes(), n
        z.extractall(work)
    print("Verified release contents", len(names), work, flush=True)
    geo = work / "data/planner/2dslam.zip"
    geo.parent.mkdir(parents=True)
    geo.hardlink_to(Path("data/planner/2dslam.zip").resolve())
    (work / "rerun").mkdir()
    lib = work / "rerun" / ("field.dll" if os.name == "nt" else "field.so")
    subprocess.run(
        ["rustc", "-O", "--crate-type=cdylib", "volume.rs", "-o", str(lib)],
        cwd=work,
        check=True,
    )

    def py(*args):
        run = subprocess.run(
            [sys.executable, "-B", "-u", *args],
            check=False,
            cwd=work,
            text=True,
            capture_output=True,
            encoding="utf8",
            errors="replace",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        if run.returncode:
            raise RuntimeError((args, run.stdout[-400:], run.stderr[-1400:]))
        return run.stdout

    def check(number):
        key = "v" + str(number)
        src = work / "volume_results" / key
        out = work / "rerun" / key
        if number == 36:
            out.mkdir()
            py(
                "-c",
                "from pathlib import Path; from dispatch import verify; verify(Path('volume_results/v36'),Path('rerun/v36'))",
            )
            assert digest(out / "summary.csv") == digest(src / "summary.csv")
            with (src / "ticks.csv").open() as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 3200
            for seed in range(46000, 46005):
                g = [r for r in rows if int(r["seed"]) == seed]
                for t in range(80):
                    block = [r for r in g if int(r["tick"]) == t]
                    assert (
                        len(block) == 8
                        and len({(r["mode"], r["rep"]) for r in block}) == 8
                    )
                    if not any(int(r["late"]) for r in g):
                        assert (
                            len(
                                {
                                    tuple(
                                        r[k]
                                        for k in (
                                            "x",
                                            "y",
                                            "nx",
                                            "ny",
                                            "digest",
                                            "proposal",
                                            "action",
                                        )
                                    )
                                    for r in block
                                }
                            )
                            == 1
                        )
            print("Reconstructed V36 responses and matched trajectories", flush=True)
            return
        scripts = {
            34: "sector_test",
            35: "v35",
            37: "v37",
            38: "replan_tube",
            39: "offset_tube",
            40: "offset_tube",
        }
        py(scripts[number] + ".py", str(out), *(["--compress"] if number == 40 else []))
        assert {p.name for p in src.iterdir()} == {p.name for p in out.iterdir()}, key
        for p in src.iterdir():
            if p.suffix == ".npz":
                with (
                    np.load(p, allow_pickle=False) as a,
                    np.load(out / p.name, allow_pickle=False) as b,
                ):
                    assert a.files == b.files and all(
                        np.array_equal(a[k], b[k], equal_nan=True) for k in a.files
                    )
            else:
                assert digest(p) == digest(out / p.name), p
        if number in (35, 37):
            print(py(key + "_audit.py", str(out))[-250:], flush=True)
        print("Matched", key, flush=True)

    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = [pool.submit(check, n) for n in (35, 38, 40, 39, 37, 34, 36)]
        errors = []
        for job in jobs:
            try:
                job.result()
            except (ValueError, RuntimeError, AssertionError, OSError) as e:
                errors.append(str(e))
        if errors:
            raise RuntimeError(errors)
    py("split_typeset.py")
    print("Verified V34–40 and typeset all three documents", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
