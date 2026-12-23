import collections
import struct
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed

from robot_sources import SIZE, D, RangeZip, span


def fetch_ur():
    z = zipfile.ZipFile(RangeZip())
    selected = [
        f
        for f in z.infolist()
        if "/Robotic_Experiments/results/" in f.filename
        and (
            f.filename.endswith(
                (
                    "/trial_results.json",
                    "/trial_config.json",
                    "/trial_events.jsonl",
                    "/results.csv",
                )
            )
            or (
                "/estimation_scene/" in f.filename
                and f.filename.endswith(
                    ("depth_m.npy", "selected_mask_eroded.png", ".json", ".txt")
                )
            )
        )
    ]
    print(
        "UR source",
        len(selected),
        collections.Counter(f.filename.split("/")[-1] for f in selected).most_common(
            15
        ),
        sum(f.compress_size for f in selected),
        flush=True,
    )
    assert len(selected) == 576
    dest = D / "ur"
    dest.mkdir(exist_ok=True)
    spans = []
    for f in sorted(selected, key=lambda t: t.header_offset):
        if (dest / f.filename).exists():
            continue
        s = f.header_offset
        e = min(SIZE, s + f.compress_size + 1024)
        if not spans or s - spans[-1][1] > 300000 or e - spans[-1][0] > 8000000:
            spans.append([s, e, [f]])
        else:
            spans[-1][1] = max(e, spans[-1][1])
            spans[-1][2].append(f)

    def receive(group):
        off, end, items = group
        data = span(off, end)
        for item in items:
            a = item.header_offset - off
            assert data[a : a + 4] == bytes.fromhex("504b0304")
            n, k = struct.unpack_from("<HH", data, a + 26)
            raw = data[a + 30 + n + k : a + 30 + n + k + item.compress_size]
            if item.compress_type == 8:
                raw = zlib.decompress(raw, -15)
            assert len(raw) == item.file_size and zlib.crc32(raw) == item.CRC
            path = dest / item.filename
            assert path.resolve().is_relative_to(dest.resolve())
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(raw)

    print("spans", len(spans), sum(b - a for a, b, l in spans), flush=True)
    with ThreadPoolExecutor(5) as pool:
        fs = [pool.submit(receive, g) for g in spans]
        for j, t in enumerate(as_completed(fs)):
            t.result()
            if j % 50 == 0:
                print("received", j, flush=True)
    for f in selected:
        assert zlib.crc32((dest / f.filename).read_bytes()) == f.CRC
    print("UR CRC verified", len(selected), flush=True)


if __name__ == "__main__":
    fetch_ur()
