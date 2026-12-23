"""Reconstruct the V41–49 release outside the working tree; never retime the host."""

import hashlib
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
    root = Path(tempfile.mkdtemp(prefix="attribution-", dir="rerun")).resolve()
    with ZipFile("geometric-memory.zip") as z:
        names = z.namelist()
        assert len(names) == len(set(names)) and z.testzip() is None
        for name in names:
            assert z.read(name) == Path(name).read_bytes(), name
        z.extractall(root)
    print("Release files:", len(names), root, flush=True)
    for rel in [
        "data/planner/2dslam.zip",
        *[
            f"data/motion/{a}.tgz"
            for a in ("walking_static", "walking_xyz", "sitting_static", "sitting_xyz")
        ],
    ]:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.hardlink_to(Path(rel).resolve())
    for file, digest in [
        ("mekf.py", "266a4dece1fd6506302af23090257b4ac706697924b4c68eebbfea30ce6d2a2a"),
        (
            "replay.py",
            "899f07641b25a4de145405b517712422c0d1921d2352f9d2716ec4dad03a9435",
        ),
        ("LICENSE", "a9e80e5d5d6cbeeb312780d6ffcc030fce463c872adbc299120c87b4d558706b"),
    ]:
        assert (
            hashlib.sha256(
                (root / "upstream/feedforward" / file).read_bytes()
            ).hexdigest()
            == digest
        )

    def py(*args):
        res = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", *args],
            cwd=root,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf8",
            errors="replace",
        )
        if res.returncode:
            raise RuntimeError((args, res.stdout[-2000:]))
        return res.stdout

    def compare(src, dst):
        assert {p.relative_to(src) for p in src.rglob("*") if p.is_file()} == {
            p.relative_to(dst) for p in dst.rglob("*") if p.is_file()
        }, src
        for p in src.rglob("*"):
            if not p.is_file():
                continue
            q = dst / p.relative_to(src)
            if p.suffix == ".npz":
                with (
                    np.load(p, allow_pickle=False) as a,
                    np.load(q, allow_pickle=False) as b,
                ):
                    assert a.files == b.files and all(
                        np.array_equal(a[k], b[k]) for k in a.files
                    ), p
            else:
                assert p.read_bytes() == q.read_bytes(), p

    def verify(n):
        src = root / "volume_results" / f"v{n}"
        dst = root / "rerun" / f"v{n}"
        if n == 41:
            py("v41.py", "volume_results/v37/episodes.csv", dst)
        if n in (42, 43, 45):
            py(f"v{n}.py", dst)
        if n == 42:
            py("v42_audit.py", dst)
        if n in (44, 46, 47):
            if n in (44, 47):
                py("v41.py", src / "episodes.csv", str(dst) + "-scale")
                compare(src / "scale", Path(str(dst) + "-scale"))
            py("v46.py" if n == 46 else f"v{n}_audit.py", src)
            if "--train" not in sys.argv:
                print("Checked archived decisions, states and effects", n, flush=True)
                return
            module = "replay" if n == 47 else "mekf"
            py(f"v{n}.py", dst, f"upstream/feedforward/{module}.py")
        if n == 49:
            py("v49.py", src, "--audit")
            py("depth_influence.py", src, str(dst) + "-diagnostic")
            compare(
                root / "volume_results" / "depth_influence",
                Path(str(dst) + "-diagnostic"),
            )
            if "--train" not in sys.argv:
                print("Replayed V49 archived observations and decisions", flush=True)
                return
            py("v49.py", dst)
        if n == 48:
            py("v48.py", src, dst)
            for file in ["trials.csv", "summary.csv"]:
                assert (src / file).read_bytes() == (dst / file).read_bytes()
            print("Replayed 7200 host receipts", flush=True)
            return
        compare(src, dst)
        print("Rebuilt", n, flush=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(verify, n) for n in (46, 49, 44, 47, 43, 48, 42, 41, 45)]
        errors = []
        for j in jobs:
            if j.exception():
                errors.append(repr(j.exception()))
        if errors:
            raise RuntimeError(errors)
    py("scale_plot.py")
    py("split_typeset.py")
    for file in ("inference.pdf", "control.pdf", "sampling.pdf"):
        with pymupdf.open(file) as a, pymupdf.open(root / file) as b:
            assert len(a) == len(b)
            for i in range(len(a)):
                assert (
                    a[i].get_text() == b[i].get_text()
                    and a[i].get_pixmap().samples == b[i].get_pixmap().samples
                ), (file, i)
            print(file, len(a), "pages render identically")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    main()
