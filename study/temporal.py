import csv
import hashlib
from pathlib import Path
import sys
import numpy as np
from tum import frames, PATH
from memory import build, plan, decide, tile_reader
from scenes import probes, oracle

out = Path(sys.argv[1] if len(sys.argv)>1 else "results")
out.mkdir(exist_ok=True, parents=True)
methods = ("min4", "point10", "adaptive", "half", "point12", "zeros")
with PATH.open("rb") as src:
    (out/"desk.sha256").write_text(hashlib.file_digest(src, "sha256").hexdigest()+"  data/desk.tgz\n")
prev = None
with (out/"temporal.csv").open("w", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(["stamp","trials","clear","unknown",*methods,"changed","false_go","false_stop"])
    data = sorted(frames(), key=lambda pair: pair[0])
    assert len(data)>1
    for stamp, z in data:
        qs = list(probes(z, str(stamp), "near", 64))
        targets = np.array([oracle(z, q) for q in qs])
        actual = targets > [q.reach for q in qs]
        reader = tile_reader(z)
        def query(index, m):
            answers = [decide(q, w, reader) for q, w in zip(qs, plan(qs, index, m))]
            return np.array([a for a, n in answers]), sum(n for a, n in answers)
        counts = []
        for m in methods:
            index = build(z, m)
            answer, n = query(index, m)
            assert np.array_equal(answer, actual)
            counts.append(n)
        assert counts[-1] <= counts[2] <= counts[0]
        if prev is not None:
            stale, _ = query(prev, "zeros")
            row = [(index!=prev).sum(), (stale & ~actual).sum(), (~stale & actual).sum()]
        else:
            row = ["", "", ""]
        writer.writerow([stamp,len(qs),actual.sum(),(targets==0).sum(),*counts,*row])
        prev = index
print(len(data), "frames; checked", len(data)*64*len(methods), "fresh-index decisions")
