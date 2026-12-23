import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def package():
    sources = [
        p
        for p in Path(".").iterdir()
        if p.suffix
        in {".py", ".md", ".tsv", ".sha256", ".typ", ".pdf", ".json", ".txt", ".html"}
    ]
    sources += [p for p in Path("expanded").rglob("*") if p.is_file()]
    sources += [p for p in Path("robot_results").glob("*") if p.is_file()]
    sources += [p for p in Path("workload_results").glob("*") if p.is_file()]
    sources += [Path("planner/Cargo.toml"), Path("planner/Cargo.lock")]
    sources += list(Path("planner/src").glob("*.rs"))
    sources += list(Path("planner_results").rglob("*.csv"))
    sources += [
        p for p in Path("planner_analysis").glob("*") if p.suffix in {".csv", ".svg"}
    ]
    sources.extend([Path("volume.rs"), Path("occupancy.rs"), Path("voxel_delta.rs")])
    sources += [
        p
        for p in Path("volume_results").rglob("*")
        if p.suffix in {".csv", ".json", ".gz", ".svg", ".txt"}
    ]
    sources.extend(
        Path("volume_results") / folder / "steps.npz"
        for folder in ("v37", "v44", "v47", "v50")
    )
    sources.extend(Path("volume_results/v46") / f"block{i}.npz" for i in range(8))
    sources.extend(
        Path("upstream/feedforward") / name
        for name in ("LICENSE", "SOURCE.md", "mekf.py", "replay.py")
    )
    sources += [
        Path("volume_results/v50/README.md"),
        Path("volume_results/v51/decisions.tsv"),
    ]
    if Path("volume_results/v52/archives.json").exists():
        sources.extend(
            Path("volume_results/v52") / f"{scene}.npz"
            for scene in ("xyz", "rpy", "360", "desk2", "floor", "room")
        )
        sources.extend(Path("volume_results/v52").glob("*.tsv"))
        sources.extend(Path("volume_results/v52").glob("*.md"))
    bundle = Path("geometric-memory.zip")
    with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as zipfile:
        for p in sorted(sources):
            zipfile.write(p, p.as_posix())
    print(bundle, bundle.stat().st_size, "bytes", flush=True)
    with ZipFile(bundle) as zipfile:
        assert zipfile.testzip() is None
        assert all(
            not set(Path(n).parts) & {"target", "data", ".git", ".venv", "rerun"}
            for n in zipfile.namelist()
        )
        if "--verify-planner" in sys.argv:
            import tempfile

            Path("rerun").mkdir(exist_ok=True)
            work = Path(tempfile.mkdtemp(prefix="planner-release-", dir="rerun"))
            zipfile.extractall(work)
            (work / "data/planner").mkdir(parents=True)
            for name in ("sena.rawlog", "ipblab.zip", "2dslam.zip"):
                p = Path("data/planner") / name
                if p.is_file():
                    (work / p).hardlink_to(p.resolve())
            subprocess.run(
                [
                    "cargo",
                    "build",
                    "--release",
                    "--locked",
                    "--offline",
                    "--manifest-path",
                    "planner/Cargo.toml",
                ],
                cwd=work,
                check=True,
            )
            subprocess.run(
                [sys.executable, "-u", "planner_verify.py"], cwd=work, check=True
            )
            subprocess.run(
                [sys.executable, "-u", "planner_recheck.py"], cwd=work, check=True
            )
        if "--verify" in sys.argv:
            import tempfile

            Path("rerun").mkdir(exist_ok=True)
            work = Path(tempfile.mkdtemp(prefix="release-", dir="rerun"))
            zipfile.extractall(work)
            for manifest in (
                "downloads.sha256",
                "expanded/desk.sha256",
                "expanded/transfer.sha256",
            ):
                for line in Path(manifest).read_text().splitlines():
                    p = Path(line.split(None, 1)[1])
                    (work / p).parent.mkdir(exist_ok=True, parents=True)
                    (work / p).hardlink_to(p.resolve())
            subprocess.run([sys.executable, "-u", "reproduce.py"], cwd=work, check=True)
            shutil.copyfile(work / "verification.json", "verification.json")


if __name__ == "__main__":
    package()
