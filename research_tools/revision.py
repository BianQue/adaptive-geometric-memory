"""Replay the new protocols without using the checkout as an output directory."""

import shutil
import subprocess
import sys
from pathlib import Path

from .archive import ROOT, STUDY, digest, prepare_data, workspace

STUDIES = {
    "inference": ("revision", "yoked"),
    "control": ("revision", "recovery"),
    "sampling": ("revision",),
}


def compare(expected, actual):
    def manifest(folder):
        return {
            f.relative_to(folder): digest(f) for f in folder.rglob("*") if f.is_file()
        }

    a, b = manifest(expected), manifest(actual)
    if not a or a != b:
        changed = sorted(str(k) for k in a.keys() | b.keys() if a.get(k) != b.get(k))
        raise ValueError(f"Output mismatch for {expected}: {changed}")
    print(f"Matched {len(a)} output(s) for {expected.parent.name}", flush=True)


def python(work, script, arg):
    subprocess.run(
        [sys.executable, "-E", "-s", "-B", "-X", "utf8", str(script), str(arg)],
        cwd=work,
        check=True,
    )


def reproduce(paper, files):
    work = workspace("revision-" + paper, ())
    source = work / "study"
    source.mkdir()
    for name in files:
        if (
            name.endswith(".py")
            or name.startswith(
                (
                    "volume_results/v50/",
                    "volume_results/v51/",
                    "volume_results/v52/",
                    "volume_results/decision_cost/",
                    "volume_results/v45/",
                )
            )
            or name
            in (
                "volume_results/motion_blocks/inputs.csv",
                "volume_results/coverage_check/inputs.csv",
                "volume_results/voxel_service/inputs.csv",
            )
        ):
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(STUDY / name, path)
    if paper == "sampling":
        prepare_data(paper, work=source)
        python(source, "v52_inputs.py", "freeze")
        for name in ["inputs.csv", "archives.json"]:
            path = Path("volume_results/v52") / name
            if digest(source / path) != digest(STUDY / path):
                raise ValueError(f"Input mismatch: {name}")
        (work / "data/v52").mkdir(parents=True)
        for tile in (source / "data/v52").glob("*.npy"):
            tile.replace(work / "data/v52" / tile.name)
    elif paper == "control":
        prepare_data(paper, work=work)
    for label in STUDIES[paper]:
        relative = Path("papers") / paper / label
        src = ROOT / relative
        dst = work / relative
        dst.mkdir(parents=True)
        for script in src.glob("*.py"):
            shutil.copyfile(script, dst / script.name)
        output = work / "output" / label
        output.parent.mkdir(exist_ok=True)
        python(work, dst / "run.py", output)
        python(work, dst / "audit.py", output)
        compare(src / "results", output)
