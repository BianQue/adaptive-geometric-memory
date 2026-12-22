import hashlib
from io import BytesIO
from pathlib import Path
import tarfile
import requests
import numpy as np
from PIL import Image

BASE = "https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_desk.tgz"
PATH = Path("data/desk.tgz")


def frames(path=PATH):
    with tarfile.open(path, "r|gz") as src:
        for record in src:
            if "/depth/" not in record.name or not record.name.endswith(".png"):
                continue
            image = Image.open(BytesIO(src.extractfile(record).read()))
            stamp = float(Path(record.name).stem)
            yield stamp, (np.asarray(image).astype(np.uint16)//5)


def download(path,url):
    if not path.exists():
        tmp = path.with_suffix(".part")
        for attempt in range(3):
            try:
                with requests.get(url, stream=True, timeout=90) as r, tmp.open("wb") as f:
                    r.raise_for_status()
                    for part in r.iter_content(2**18):
                        f.write(part)
                tmp.replace(path)
                break
            except requests.RequestException:
                if attempt==2:
                    raise
    with path.open("rb") as f:
        print(hashlib.file_digest(f, "sha256").hexdigest(), path)

if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        tasks = [pool.submit(download,Path(f"data/{s}.tgz"),
                 BASE.replace("freiburg1",f"freiburg{i}").replace("_desk.",f"_{s}."))
                 for i,s in [(1,"desk"),(1,"plant"),(3,"cabinet")]]
        for task in tasks:
            task.result()
