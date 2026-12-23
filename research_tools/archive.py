"""Verify the pinned research tree and create private, disposable workspaces."""

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "study"
RESULTS = STUDY / "volume_results"
BASELINE = "0e922844e782621f624b8d4630b02acda053835a"
MANIFEST = ROOT / "docs/baseline.sha256"
MANIFEST_SHA256 = "521402d7b6c523a98346c0a94a4e64301285a6acd33c109ebbdee0cc4f36a6d4"


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def verify_study():
    if digest(MANIFEST) != MANIFEST_SHA256:
        raise ValueError("Baseline manifest differs from the pinned version")
    files = []
    for line in MANIFEST.read_text(encoding="utf8").splitlines():
        expected, name = line.split("  ", 1)
        src = STUDY / name
        if not src.is_file() or digest(src) != expected:
            raise ValueError(f"Missing or modified reference: study/{name}")
        files.append(name)
    print(f"{len(files)} study files match {BASELINE[:7]}", flush=True)
    return files


def inputs(paper):
    if paper == "control":
        yield (
            "planner/2dslam.zip",
            "https://www.ipb.uni-bonn.de/html/projects/kuang2023ral/2dslam.zip",
            "ce1971c8bb414bad95c194d161927b1f15a05ca6c488e7a0a15ec6925103765c",
        )
    if paper == "sampling":
        for rec in json.loads(
            (RESULTS / "v52/archives.json").read_text(encoding="utf8")
        ):
            yield f"v52/{rec['scene']}.tgz", rec["url"], rec["sha256"]


def download(path, url, expected):
    path.parent.mkdir(exist_ok=True, parents=True)
    print(f"Downloading {url}", flush=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        part = Path(tmp) / path.name
        with urlopen(url, timeout=120) as src, part.open("wb") as out:
            shutil.copyfileobj(src, out, 1024 * 1024)
        if digest(part) != expected:
            raise ValueError(f"Download did not match the locked SHA-256: {url}")
        part.replace(path)


def prepare_data(paper, *, fetch=False, work=None):
    for rel, url, expected in inputs(paper):
        path = ROOT / "data" / rel
        if not path.is_file():
            if not fetch:
                raise FileNotFoundError(
                    f"Missing data/{rel}. Run python research.py fetch {paper}."
                )
            download(path, url, expected)
        if digest(path) != expected:
            raise ValueError(
                f"SHA-256 mismatch for {path}. See docs/data.md. File left in place."
            )
        print(f"Checked data/{rel}", flush=True)
        if work:
            target = work / "data" / rel
            target.parent.mkdir(exist_ok=True, parents=True)
            try:
                target.hardlink_to(path)
            except OSError:
                shutil.copyfile(path, target)


def workspace(label, files):
    runs = ROOT / "rerun"
    runs.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=label + "-", dir=runs))
    print(f"Workspace: {work}", flush=True)
    for name in files:
        dest = work / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(STUDY / name, dest)
    return work
