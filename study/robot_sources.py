import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

D = Path("data/real")
D.mkdir(exist_ok=True, parents=True)
REV = "af288f2a470189c3991db73873f9d64171620a43"
CRIA = f"https://huggingface.co/datasets/Joringell/CRIA/resolve/{REV}/articulated/microwave/"
PICK = "https://zenodo.org/records/22874375/files/Dataset.zip?download=1"
SIZE = 1832626159


def fetch(url, headers=None):
    for i in range(8):
        try:
            with requests.get(url, headers=headers, timeout=(12, 45), stream=True) as r:
                r.raise_for_status()
                if headers and (
                    r.status_code != 206
                    or r.headers.get("Content-Range")
                    != "bytes " + headers["Range"][6:] + "/" + str(SIZE)
                ):
                    raise ValueError("range mismatch")
                return r.content
        except (requests.RequestException, ValueError):
            if i == 7:
                raise
            time.sleep(min(24, 2**i))


def get_file(name, url, signature):
    p = D / name
    if not p.exists():
        data = fetch(url)
        if not data.startswith(signature):
            raise ValueError(name)
        p.write_bytes(data)
    return p


def raw(i):
    name = f"episode_{i:06d}.parquet"
    return get_file(name, CRIA + "data/chunk-000/" + name, b"PAR1")


class RangeZip:
    def __init__(self):
        self.pos = 0

    def seekable(self):
        return True

    def seek(self, o, w=0):
        self.pos = [0, self.pos, SIZE][w] + o
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        if self.pos >= SIZE:
            return b""
        end = min(SIZE, self.pos + n) if n >= 0 else SIZE
        if self.pos == end:
            return b""
        off = self.pos
        self.pos = end
        return span(off, end)


def span(off, end):
    p = D / f"ur_{off}_{end}.bin"
    if not p.exists() or p.stat().st_size != end - off:
        data = fetch(PICK, {"Range": f"bytes={off}-{end - 1}"})
        if len(data) != end - off:
            raise IOError("bad length")
        p.write_bytes(data)
    return p.read_bytes()


def download_cria():
    with ThreadPoolExecutor(5) as pool:
        for _ in pool.map(raw, range(1, 151)):
            pass
