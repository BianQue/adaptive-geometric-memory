"""Rebuild the focused papers and check V50–53 in an isolated release."""

import hashlib
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pymupdf


def main():
    Path("rerun").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="focus-", dir="rerun")).resolve()
    with ZipFile("geometric-memory.zip") as z:
        assert len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None
        for n in z.namelist():
            assert (
                not set(Path(n).parts)
                & {"data", "rerun", ".git", ".venv", "__pycache__"}
                and z.read(n) == Path(n).read_bytes()
            ), n
        z.extractall(root)
        print("Verified archive", len(z.namelist()), root, flush=True)
    out = root / "rerun"
    out.mkdir()
    results = root / "volume_results"

    def link(rel):
        p = root / rel
        p.parent.mkdir(exist_ok=True, parents=True)
        p.hardlink_to(Path(rel).resolve())

    link("data/planner/2dslam.zip")

    def py(*args):
        res = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", *args],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf8",
            errors="replace",
            check=False,
        )
        if res.returncode:
            raise RuntimeError((args, res.stdout[-350:], res.stderr[-1350:]))
        return res.stdout

    def equal(folder, dst):
        omitted = (
            {"inputs.csv", "archives.json"}
            if folder.name == "v52"
            else {"ticks.csv", "system.csv"}
            if folder.name == "v53"
            else set()
        )
        expected = {
            p.name for p in folder.iterdir() if p.suffix in {".csv", ".json", ".npz"}
        } - omitted
        assert expected and expected == {p.name for p in dst.iterdir()}, (
            folder,
            expected,
        )
        for f in dst.iterdir():
            p = folder / f.name
            if f.suffix == ".npz":
                with (
                    np.load(f, allow_pickle=False) as a,
                    np.load(p, allow_pickle=False) as b,
                ):
                    assert set(a.files) == set(b.files) and all(
                        np.array_equal(a[k], b[k]) for k in a.files
                    ), f
            elif f.suffix in {".json", ".csv"}:
                assert f.read_bytes() == p.read_bytes(), p
            else:
                raise AssertionError(f)

    def check(n):
        name = f"v{n}" if n else "decision_cost"
        src = results / name
        dst = out / name
        if n == 50:
            if "--train" in sys.argv:
                py("v50.py", dst)
                py("v50_stats.py", dst)
                equal(src, dst)
            print(py("v50_audit.py", src)[-205:], flush=True)
        elif n == 51:
            py("v51.py", dst)
            equal(src, dst)
            print(py("v51_check.py", dst)[-265:], flush=True)
        elif n == 52:
            manifest = json.loads((src / "archives.json").read_text())
            for rec in manifest:
                if "excluded" not in rec:
                    link("data/v52/" + rec["scene"] + ".tgz")
            if "--train" in sys.argv:
                py("v52_inputs.py", "freeze")
                py("v52.py", dst)
                equal(src, dst)
            print(py("v52_audit.py", src)[-240:], flush=True)
        elif n == 53:
            py("v53.py", src, dst)
            equal(src, dst)
        else:
            py("decision_cost.py", dst)
            equal(src, dst)
        print("Checked", name, flush=True)

    jobs = [50, 51, 53, 0] if "--core" in sys.argv else [50, 52, 51, 53, 0]
    with ThreadPoolExecutor(max_workers=3) as pool:
        work = [pool.submit(check, n) for n in jobs]
        errors = [repr(job.exception()) for job in work if job.exception()]
    if errors:
        raise RuntimeError(errors)
    py("split_typeset.py")
    for stem in (
        "inference",
        "control",
        "sampling",
        "inference_supplement",
        "control_supplement",
    ):
        p = Path(stem + ".pdf")
        with pymupdf.open(p) as a, pymupdf.open(root / p) as b:
            assert len(a) == len(b)
            for i in range(len(a)):
                assert (
                    a[i].get_text() == b[i].get_text()
                    and a[i].get_pixmap().samples == b[i].get_pixmap().samples
                ), (p, i)
            print(p, len(a), "pages agree", flush=True)
    print(
        "SHA-256", hashlib.sha256(Path("geometric-memory.zip").read_bytes()).hexdigest()
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
