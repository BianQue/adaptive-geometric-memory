"""Fetch TUM archives into ignored storage, then freeze the input manifest."""

import csv
import hashlib
import io
import json
import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

import numpy as np
import requests
from PIL import Image

SCENES = ("xyz", "rpy", "360", "desk2", "floor", "room")
ROOT = Path("data/v52")
LOCK = Path("volume_results/v52")
BASE = "https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_"


def fetch(scene):
    dst = ROOT / f"{scene}.tgz"
    if dst.exists():
        return
    tmp = dst.with_suffix(".part")
    for attempt in range(3):
        try:
            with requests.get(BASE + dst.name, stream=True, timeout=(20, 70)) as r:
                r.raise_for_status()
                if r.status_code != 200:
                    raise ValueError(r.status_code)
                with tmp.open("wb") as f:
                    for block in r.iter_content(2**20):
                        f.write(block)
                if (
                    int(r.headers.get("Content-Length", tmp.stat().st_size))
                    != tmp.stat().st_size
                ):
                    raise ValueError("short download")
                with tarfile.open(tmp) as src:
                    src.next()
            tmp.replace(dst)
            print(scene, dst.stat().st_size, flush=True)
            return
        except (
            requests.RequestException,
            OSError,
            tarfile.TarError,
            ValueError,
        ) as err:
            print(scene, attempt + 1, str(err), flush=True)
            with (ROOT / f"{scene}.log").open("a") as f:
                print(attempt + 1, type(err).__name__, str(err), file=f)


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def prior_hashes():
    prior = set()
    for folder in ("motion_blocks", "coverage_check", "voxel_service"):
        with (LOCK.parent / folder / "inputs.csv").open() as src:
            prior.update(row["sha256"] for row in csv.DictReader(src))
    return prior


def prepare(scene, prior):
    path = ROOT / f"{scene}.tgz"
    info = {"scene": scene, "url": BASE + path.name}
    if not path.exists():
        failures = (ROOT / f"{scene}.log").read_text().splitlines()
        assert len(failures) >= 3
        return dict(info, excluded="download failed", attempts=failures), []
    info.update(bytes=path.stat().st_size, sha256=digest(path))
    items = {}
    with tarfile.open(path, "r|gz") as arc:
        for f in arc:
            if f.isfile() and "/depth/" in f.name and f.name.endswith(".png"):
                key = int(Decimal(Path(f.name).stem) * 1000000)
                if key in items:
                    return dict(info, excluded="duplicate timestamp"), []
                items[key] = (f.name, arc.extractfile(f).read())
    info["frames"] = len(items)
    if len(items) < 401:
        return dict(info, excluded="fewer than 401 frames"), []
    rows = []
    tiles = np.empty((401, 192, 1600), np.uint16)
    for t, key in enumerate(sorted(items)[:401]):
        name, raw = items[key]
        sha = hashlib.sha256(raw).hexdigest()
        if sha in prior:
            return dict(info, excluded="previous PNG", overlap=sha), []
        try:
            depth = np.asarray(Image.open(io.BytesIO(raw)))
        except OSError:
            return dict(info, excluded="invalid PNG", member=name), []
        if depth.shape != (480, 640) or depth.dtype != np.uint16:
            return dict(info, excluded="invalid depth format", member=name), []
        tiles[t] = (
            (depth // 5)
            .reshape(12, 40, 16, 40)
            .transpose(0, 2, 1, 3)
            .reshape(192, 1600)
        )
        rows.append((scene, t, key, name, sha))
    info["tiles_sha256"] = hashlib.sha256(tiles).hexdigest()
    np.save(ROOT / f"{scene}.npy", tiles)
    return info, rows


def freeze():
    prior = prior_hashes()
    manifest, rows = [], []
    for scene in SCENES:
        info, images = prepare(scene, prior)
        print(info, flush=True)
        manifest.append(info)
        rows.extend(images)
    assert rows and len({r[-1] for r in rows}) == len(rows)
    LOCK.mkdir(exist_ok=True, parents=True)
    table = io.StringIO()
    csv.writer(table, lineterminator="\n").writerows(
        [("scene", "t", "us", "member", "sha256"), *rows]
    )
    for name, text in [
        ("archives.json", json.dumps(manifest, indent=2) + "\n"),
        ("inputs.csv", table.getvalue()),
    ]:
        dst = LOCK / name
        if dst.exists():
            if dst.read_text() != text:
                raise ValueError(f"input lock mismatch: {dst}")
        else:
            dst.write_text(text, newline="\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    if sys.argv[1:] == ["fetch"]:
        ROOT.mkdir(exist_ok=True, parents=True)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(fetch, SCENES))
    elif sys.argv[1:] == ["freeze"]:
        freeze()
    else:
        raise SystemExit("usage: python v52_inputs.py fetch|freeze")
