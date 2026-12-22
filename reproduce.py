from pathlib import Path
import gzip
import sys
import subprocess
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import platform
from scenes import prepare
from checks import checks


def command(*args):
    subprocess.run([sys.executable, *args], check=True)


def hash_inputs():
    for manifest in ("downloads.sha256","expanded/desk.sha256","expanded/transfer.sha256"):
        for line in Path(manifest).read_text().splitlines():
            digest, path = line.split(None,1)
            with open(path,"rb") as f:
                assert hashlib.file_digest(f,"sha256").hexdigest()==digest, path


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    if "--fetch" in sys.argv:
        command("acquire.py")
        command("tum.py")
    hash_inputs()
    checks()
    prepare()
    dest = Path("rerun/clean")
    dest.mkdir(exist_ok=True,parents=True)
    jobs = [["experiment.py","--out",dest],["contact.py",dest],["board.py",dest],["temporal.py",dest],
            ["stress.py",dest],["motion.py",dest],["transfer.py",dest]]
    with ThreadPoolExecutor(4) as pool:
        todo = [pool.submit(command,*args) for args in jobs]
        for task in todo:
            task.result()
    command("sweep.py",dest)
    command("route.py",dest)
    command("margin.py",dest)
    command("statistics_report.py",dest)
    command("figures.py",dest)
    expected = Path("expanded")
    matches = {}
    for f in sorted(expected.rglob("*")):
        if f.suffix not in (".csv",".gz",".svg"):
            continue
        rel = f.relative_to(expected)
        def payload(p):
            return gzip.decompress(p.read_bytes()) if p.suffix==".gz" else p.read_bytes()
        raw = payload(f)
        assert payload(dest/rel)==raw, rel
        matches[str(rel)] = hashlib.sha256(raw).hexdigest()
    assert len(matches) == 67, len(matches)
    record = dict(python=platform.python_version(),os=platform.system(),verified=matches)
    Path("verification.json").write_text(json.dumps(record,indent=2))
    print(len(matches),"decompressed tables and SVGs matched")


if __name__=="__main__":
    main()
