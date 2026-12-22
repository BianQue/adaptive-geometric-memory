from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import subprocess
import sys
import shutil


def package():
    sources = [p for p in Path(".").iterdir() if p.suffix in
               {".py",".md",".tsv",".sha256",".typ",".pdf",".json",".txt",".html"}]
    sources += [p for p in Path("expanded").rglob("*") if p.is_file()]
    sources += [p for p in Path("robot_results").glob("*") if p.is_file()]
    sources += [p for p in Path("workload_results").glob("*") if p.is_file()]
    bundle = Path("geometric-memory.zip")
    with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as zipfile:
        for p in sorted(sources):
            zipfile.write(p,p.as_posix())
    print(bundle,bundle.stat().st_size,"bytes",flush=True)
    with ZipFile(bundle) as zipfile:
        assert zipfile.testzip() is None
        if "--verify" in sys.argv:
            import tempfile
            Path("rerun").mkdir(exist_ok=True)
            work = Path(tempfile.mkdtemp(prefix="release-", dir="rerun"))
            zipfile.extractall(work)
            for manifest in ("downloads.sha256","expanded/desk.sha256","expanded/transfer.sha256"):
                for line in Path(manifest).read_text().splitlines():
                    p = Path(line.split(None,1)[1])
                    (work/p).parent.mkdir(exist_ok=True,parents=True)
                    (work/p).hardlink_to(p.resolve())
            subprocess.run([sys.executable,"-u","reproduce.py"],cwd=work,check=True)
            shutil.copyfile(work/"verification.json","verification.json")


if __name__=="__main__":
    package()
