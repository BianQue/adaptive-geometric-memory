import concurrent.futures as cf
import hashlib
import tarfile
import time
from pathlib import Path

import requests

TUM = ("walking_static", "walking_xyz", "sitting_static", "sitting_xyz")
ROOT = Path("data/motion")
BASE = "https://cvg.cit.tum.de/rgbd/dataset/freiburg3/rgbd_dataset_freiburg3_"


def fetch(name):
    ROOT.mkdir(parents=True, exist_ok=True)
    dst = ROOT / (name + ".tgz")
    tmp = dst.with_suffix(".part")
    if not dst.exists():
        for trial in range(4):
            try:
                with requests.get(
                    BASE + name + ".tgz", stream=True, timeout=(15, 55)
                ) as r:
                    r.raise_for_status()
                    if r.status_code != 200:
                        raise ValueError(("incomplete archive", r.status_code))
                    with tmp.open("wb") as f:
                        for b in r.iter_content(2**20):
                            f.write(b)
                    if "Content-Length" in r.headers:
                        assert tmp.stat().st_size == int(r.headers["Content-Length"])
                with tarfile.open(tmp) as f:
                    assert (
                        sum("/depth/" in n and n.endswith(".png") for n in f.getnames())
                        >= 96
                    )
                tmp.replace(dst)
                break
            except (
                OSError,
                ValueError,
                requests.RequestException,
                tarfile.TarError,
            ) as e:
                print(name, trial, type(e).__name__, flush=True)
                if trial == 3:
                    raise
                time.sleep(2)
    with dst.open("rb") as f:
        print(
            name,
            dst.stat().st_size,
            hashlib.file_digest(f, "sha256").hexdigest(),
            flush=True,
        )


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(fetch, n) for n in TUM]
        for job in jobs:
            job.result()
