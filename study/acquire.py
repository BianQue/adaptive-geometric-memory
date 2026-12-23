from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import time
import requests

MB = "https://vision.middlebury.edu/stereo/data/scenes2014/datasets/"
ETH = "https://www.eth3d.net/data/"
SCENES = ("Adirondack Jadeplant Motorcycle Piano Pipes Playroom Playtable Recycle Shelves "
          "Vintage Backpack Bicycle1 Cable Classroom1 Couch Flowers Mask Shopvac Sticks "
          "Storage Sword1 Sword2 Umbrella").split()
ROOT = Path("data")


def fetch(item):
    path, url = item
    path.parent.mkdir(exist_ok=True, parents=True)
    for attempt in range(3):
        try:
            if not path.exists():
                r = requests.get(url, timeout=65)
                r.raise_for_status()
                start = {".pfm": b"Pf", ".txt": b"cam0", ".7z": b"7z"}[path.suffix]
                if not r.content.startswith(start):
                    raise ValueError("Invalid response: " + url)
                tmp = path.with_suffix(path.suffix + ".part")
                tmp.write_bytes(r.content)
                tmp.replace(path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            print(path, path.stat().st_size, flush=True)
            return f"{digest}  {path.as_posix()}"
        except (requests.RequestException, ValueError) as error:
            print(url, str(error), flush=True)
            time.sleep(attempt + 1)
    return f"MISSING  {path.as_posix()}"


if __name__ == "__main__":
    jobs = [(ROOT / f, ETH + f) for f in ("two_view_training.7z", "two_view_training_gt.7z")]
    jobs += [(ROOT / "MB" / s / f, MB + s + "-perfect/" + f)
             for s in SCENES for f in ("calib.txt", "disp0.pfm")]
    with ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(fetch, jobs))
    (ROOT / "downloads.sha256").write_text("\n".join(rows) + "\n")
    if any(row.startswith("MISSING") for row in rows):
        raise RuntimeError("See data/downloads.sha256 for failures")
