import hashlib
import io
import re
import tarfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests
from PIL import Image

ROOT = Path("data/workload")
UW = "https://rgbd-dataset.cs.washington.edu/dataset/rgbd-scenes/"
BONN = "https://www.ipb.uni-bonn.de/html/projects/rgbd_dynamic2019/rgbd_bonn_"
WASHINGTON = [
    "desk_1",
    "desk_2",
    "desk_3",
    "kitchen_small_1",
    "meeting_small_1",
    "table_1",
    "table_small_1",
    "table_small_2",
]
EXTERNAL = ["desk_1", "kitchen_small_1"]
DYNAMIC = [
    "balloon",
    "balloon_tracking",
    "crowd",
    "kidnapping_box",
    "moving_nonobstructing_box",
    "moving_obstructing_box",
    "person_tracking",
    "placing_nonobstructing_box",
    "placing_obstructing_box",
    "removing_nonobstructing_box",
    "removing_obstructing_box",
    "synchronous",
]


REPEAT = [
    "balloon2",
    "balloon_tracking2",
    "crowd2",
    "crowd3",
    "kidnapping_box2",
    "moving_nonobstructing_box2",
    "moving_obstructing_box2",
    "person_tracking2",
    "placing_nonobstructing_box2",
    "placing_nonobstructing_box3",
    "removing_nonobstructing_box2",
    "synchronous2",
]


def source(scene):
    if scene in WASHINGTON:
        return UW + scene + ".tar"
    if scene in DYNAMIC + REPEAT:
        return BONN + scene + ".zip"
    raise ValueError(scene)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(scene):
    url = source(scene)
    p = ROOT / Path(url).name
    if not p.exists():
        tmp = p.with_suffix(".part")
        stream = Remote(url)
        with tmp.open("ab") as out:
            stream.seek(out.tell())
            while stream.at < stream.size:
                out.write(stream.read(4 * 1024**2))
        with tarfile.open(tmp) as arc:
            assert len(arc.getnames()) > 10
        tmp.replace(p)
    print(p.name, p.stat().st_size, digest(p), flush=True)
    return p


class Remote(io.RawIOBase):
    def __init__(self, url):
        self.url = url
        self.at = 0
        self.size = None
        self.session = requests.Session()
        self.read(1)
        self.at = 0

    def seek(self, n, whence=0):
        self.at = [0, self.at, self.size][whence] + n
        return self.at

    def tell(self):
        return self.at

    def read(self, n=-1):
        end = self.size if n == -1 else self.at + n
        if self.size is not None:
            end = min(end, self.size)
        if end <= self.at:
            return b""
        for attempt in range(5):
            try:
                span = f"{self.at}-{end - 1}"
                r = self.session.get(
                    self.url, headers={"Range": "bytes=" + span}, timeout=40
                )
                r.raise_for_status()
                header, total = r.headers["Content-Range"].split("/")
                if header != "bytes " + span or len(r.content) != end - self.at:
                    raise OSError(header)
                self.size = int(total)
                self.at = end
                return r.content
            except (requests.RequestException, OSError, KeyError):
                if attempt == 4:
                    raise
                time.sleep(1 + attempt)


def pairs(names):
    starts = np.linspace(0, len(names) - 2, 16, dtype=int)
    if min(np.diff(starts)) < 2:
        raise ValueError("Too few frames")
    return [names[i + j] for i in starts for j in (0, 1)]


def selective(scene):
    folder = ROOT / scene
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "files.txt").exists():
        return
    stream = Remote(source(scene))
    with zipfile.ZipFile(stream) as f:
        all_frames = sorted(
            n for n in f.namelist() if "/depth/" in "/" + n and n.endswith(".png")
        )
        names = pairs(all_frames)
        print(scene, len(all_frames), names[0], flush=True)
        for name in names:
            out = folder / Path(name).name
            info = f.getinfo(name)
            if out.exists() and zipfile.crc32(out.read_bytes()) == info.CRC:
                continue
            stream.seek(info.header_offset)
            block = stream.read(info.compress_size + 1024)
            local = zipfile.ZipInfo(info.filename)
            local.header_offset = 0
            for attr in [
                "compress_type",
                "compress_size",
                "file_size",
                "CRC",
                "flag_bits",
            ]:
                setattr(local, attr, getattr(info, attr))
            old = f.fp
            try:
                f.fp = io.BytesIO(block)
                content = f.read(local)
            finally:
                f.fp = old
            out.write_bytes(content)
    (folder / "files.txt").write_text("\n".join(names) + "\n", encoding="utf8")
    print("cached", scene, flush=True)


def load(scene):
    if scene in WASHINGTON:
        with tarfile.open(ROOT / (scene + ".tar")) as arc:
            names = pairs(
                sorted(
                    [s for s in arc.getnames() if s.endswith("_depth.png")],
                    key=lambda s: int(re.search(r"_(\d+)_depth", s)[1]),
                )
            )
            pictures = {name: arc.extractfile(name).read() for name in names}
    else:
        folder = ROOT / scene
        names = (folder / "files.txt").read_text(encoding="utf8").splitlines()
        pictures = {n: (folder / Path(n).name).read_bytes() for n in names}
    for name in names:
        raw = pictures[name]
        a = np.asarray(Image.open(io.BytesIO(raw)))
        assert a.dtype == np.uint16 and a.shape == (480, 640)
        z = a if scene in WASHINGTON else a // 5
        assert z.max() <= 32767
        yield name, hashlib.sha256(raw).hexdigest(), z


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        jobs = [pool.submit(selective, s) for s in DYNAMIC + REPEAT] + [
            pool.submit(fetch, s) for s in WASHINGTON
        ]
        for job in jobs:
            job.result()
