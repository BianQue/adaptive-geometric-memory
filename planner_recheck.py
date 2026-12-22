import hashlib
import json
import tempfile
from pathlib import Path

from planner_report import coupling, plot
from planner_skip import run


def verify():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    Path("rerun").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="gaps-", dir="rerun"))
    run(out)
    coupling(out)
    plot(out)
    ref = Path("planner_analysis")
    assert {p.name for p in ref.iterdir()} == {p.name for p in out.iterdir()}
    digests = {}
    for p in sorted(ref.iterdir()):
        assert (out / p.name).read_bytes() == p.read_bytes(), p.name
        digests[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
    print("Verified interruption, gap and figure outputs", len(digests), out)
    (out / "verification.json").write_text(json.dumps(digests, indent=2) + "\n")


if __name__ == "__main__":
    verify()
