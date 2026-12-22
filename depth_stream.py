import hashlib
import io
import re
import tarfile
from decimal import Decimal
from pathlib import Path

import numpy as np
from PIL import Image

from motion_fetch import ROOT, TUM
from workload_data import WASHINGTON


def read_movie(name, limit=160):
    tum = name in TUM
    assert tum or name in WASHINGTON
    path = ROOT / (name + ".tgz") if tum else Path("data/workload") / (name + ".tar")
    with path.open("rb") as src:
        sha = hashlib.file_digest(src, "sha256").hexdigest()
    items = {}
    with tarfile.open(path, mode="r|*") as arc:
        for f in arc:
            if not f.isfile():
                continue
            if tum:
                if "/depth/" not in f.name or not f.name.endswith(".png"):
                    continue
                key = int(Decimal(Path(f.name).stem) * 1000000)
            else:
                match = re.search(r"_(\d+)_depth.png$", f.name)
                if not match:
                    continue
                key = int(match[1])
            assert key not in items
            items[key] = arc.extractfile(f).read()
    keys = sorted(items)[: limit if tum else 96]
    assert len(keys) >= 96
    if not tum:
        assert np.all(np.diff(keys) == 1)
    manifest = []
    frames = []
    for key in keys:
        raw = items[key]
        depth = np.asarray(Image.open(io.BytesIO(raw)))
        assert depth.shape == (480, 640) and depth.dtype == np.uint16
        frames.append(depth // 5 if tum else depth)
        manifest.append(
            {
                "scene": name,
                "archive": sha,
                "key": key,
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
    return np.stack(frames), keys, manifest
