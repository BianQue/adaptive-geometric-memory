import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

D = Path("data/real")
BASE = "https://zenodo.org/records/4578539/files/"


def getmeta():
    path = D / "hsr.json"
    if not path.exists():
        for i in range(5):
            try:
                r = requests.get("https://zenodo.org/api/records/4578539", timeout=20)
                r.raise_for_status()
                obj = r.json()
                assert obj["metadata"]["license"]["id"] == "cc-by-4.0"
                path.write_text(json.dumps(obj))
                break
            except requests.RequestException:
                time.sleep(i + 2)
    return json.loads(path.read_text())


def download(f):
    name = f["key"]
    path = D / name
    size = f["size"]
    step = 32 * 1024**2

    def verify(path):
        with path.open("rb") as h:
            assert (
                path.stat().st_size == size
                and "md5:" + hashlib.file_digest(h, "md5").hexdigest() == f["checksum"]
            ), name
        print("verified", name, size, flush=True)

    if path.exists():
        return verify(path)
    tmp = D / (name + ".range")
    fresh = not tmp.exists()
    if fresh:
        with tmp.open("wb") as h:
            h.truncate(size)

    def piece(i):
        end = min(i + step, size) - 1
        done = D / (name + "." + str(i) + ".ok")
        if done.exists() and not fresh:
            return
        for j in range(7):
            try:
                url = BASE + name + "?download=1"
                with requests.get(
                    url,
                    headers={"Range": f"bytes={i}-{end}"},
                    timeout=(15, 60),
                    stream=True,
                ) as r:
                    r.raise_for_status()
                    if (
                        r.status_code != 206
                        or r.headers.get("Content-Range") != f"bytes {i}-{end}/{size}"
                    ):
                        raise ValueError(
                            (r.status_code, r.headers.get("Content-Range"))
                        )
                    n = 0
                    with tmp.open("r+b") as h:
                        h.seek(i)
                        for data in r.iter_content(262144):
                            n += h.write(data)
                    if n != end - i + 1:
                        raise ValueError(n)
                    done.touch()
                    return
            except (requests.RequestException, ValueError) as e:
                if j in (0, 3, 6):
                    print(name, i, j, str(e)[:95], flush=True)
                if j == 6:
                    raise
                time.sleep(min(48, 2 ** (j + 1)))

    with ThreadPoolExecutor(4 if size < 1e9 else 3) as pool:
        jobs = [pool.submit(piece, i) for i in range(0, size, step)]
        for j, future in enumerate(as_completed(jobs), 1):
            future.result()
            if j % 8 == 0:
                print(name, j, len(jobs), flush=True)
    verify(tmp)
    tmp.replace(path)


def download_hsr():
    D.mkdir(exist_ok=True, parents=True)
    a = getmeta()
    files = sorted(a["files"], key=lambda x: x["size"])
    print([(f["key"], f["checksum"]) for f in files], flush=True)
    with ThreadPoolExecutor(3) as pool:
        fs = [pool.submit(download, f) for f in files]
        for f in as_completed(fs):
            f.result()


if __name__ == "__main__":
    download_hsr()
