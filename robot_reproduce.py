import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path

import robot_analysis as analysis
import robot_check
import robot_diagnostics
import robot_figure
import robot_hsr
import robot_integral
import robot_masks
import robot_sensitivity
import robot_stress
import robot_transfer
from robot_fetch import download_hsr
from robot_sources import download_cria
from robot_ur import fetch_ur

EXPECTED = Path("robot_results")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(out, fetch, hsr):
    if fetch:
        download_cria()
        fetch_ur()
        if hsr:
            download_hsr()
    if not fetch:
        for key in ("depth.png", "meta.mat"):
            if not (analysis.D / key).is_file():
                raise FileNotFoundError(key)
    analysis.graspnet(out)
    for row in Path("robot_inputs.sha256").read_text().splitlines():
        checksum, path = row.split("  ", 1)
        if digest(Path(path)) != checksum:
            raise ValueError(path)
    analysis.ur(out)
    analysis.cria(out)
    robot_masks.run(out)
    robot_stress.stress(out)
    robot_sensitivity.run(out)
    robot_diagnostics.run(out)
    robot_check.exhaustive(out)
    integrated = robot_integral.ur_integral()
    robot_integral.collect(out, integrated)
    robot_figure.render(out)
    robot_transfer.curves(out)
    if hsr:
        for split in ("validation", "train", "test"):
            robot_hsr.parse(split, out)
        robot_transfer.curves(out, hsr=True)
        rows = []
        for split in ("validation", "train", "test"):
            with (out / f"hsr_{split}.csv").open() as f:
                rows.extend(csv.DictReader(f))
        assert (
            len(set(r["id"] for r in rows)) == 121
            and len(set(r["sha256"] for r in rows)) == 121
        )


def compare(out, hsr):
    def inventory(folder):
        return {
            p.name: digest(p)
            for p in sorted(folder.glob("*"))
            if p.is_file() and (hsr or not p.name.startswith("hsr_"))
        }

    expected = inventory(EXPECTED)
    observed = inventory(out)
    diff = [
        p
        for p in sorted(expected.keys() | observed.keys())
        if expected.get(p) != observed.get(p)
    ]
    if diff or not expected:
        raise ValueError(("output mismatch", diff))
    name = "robot_verification.json" if hsr else "robot_core_verification.json"
    Path(name).write_text(
        json.dumps(
            {
                "scope": "all" if hsr else "excluding HSR",
                "input_manifest": digest(Path("robot_inputs.sha256")),
                "matched_files": len(observed),
                "outputs": observed,
            },
            indent=2,
        )
        + chr(10)
    )
    print("Verified", len(observed), "output hashes")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--with-hsr", action="store_true")
    args = parser.parse_args()
    Path("rerun").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="robots-", dir="rerun"))
    print("New outputs:", out)
    run(out, args.fetch, args.with_hsr)
    compare(out, args.with_hsr)
