import csv
from pathlib import Path
import hashlib
import sys
import numpy as np
from scenes import oracle, probes
from memory import build, plan, decide, tile_reader
from tum import frames

out = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
names = ("min4","adaptive","point10","point12","zeros")
with (out/"transfer.csv").open("w",newline="") as f, (out/"transfer.sha256").open("w") as h:
    wr = csv.writer(f)
    wr.writerow(["scene","stamp","trials","clear","holes",*names])
    for scene in ("plant","cabinet"):
        path = Path(f"data/{scene}.tgz")
        with path.open("rb") as src:
            print(hashlib.file_digest(src,"sha256").hexdigest(),path.as_posix(),file=h)
        seq = sorted(frames(path),key=lambda e:e[0])
        print(scene,len(seq))
        for stamp,z in seq[::10]:
            qs = list(probes(z,str(stamp),"near",64))
            depth = np.array([oracle(z,q) for q in qs])
            gt = depth > [q.reach for q in qs]
            row = [scene,stamp,len(qs),gt.sum(),(depth==0).sum()]
            for m in names:
                w = plan(qs,build(z,m),m)
                a,r = zip(*(decide(q,v,tile_reader(z)) for q,v in zip(qs,w)))
                assert np.array_equal(a,gt)
                row.append(sum(r))
            wr.writerow(row)
        del seq
