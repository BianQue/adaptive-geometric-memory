from pathlib import Path
import csv
import io
import sys
import tarfile
import numpy as np
from scipy.spatial.transform import Rotation, Slerp
from scenes import probes, oracle
from memory import plan, decide, tile_reader, build
from tum import PATH, frames


def poses(stamps):
    with tarfile.open(PATH,"r|gz") as archive:
        for f in archive:
            if f.name.endswith("/groundtruth.txt"):
                a = np.loadtxt(io.BytesIO(archive.extractfile(f).read()))
                break
    t = a[:,0]
    dt = np.clip(stamps, t[0], t[-1])
    print("clamped pose times",np.count_nonzero(dt!=stamps))
    rot = Slerp(t,Rotation.from_quat(a[:,4:]))(dt).as_matrix()
    trans = 1000*np.stack([np.interp(dt,t,c) for c in a[:,1:4].T],axis=1)
    return rot, trans


def warp(old, r, t):
    y,x = np.nonzero(old)
    z = old[y,x]
    pts = np.array([(x-318.6)*z/517.3,(y-255.3)*z/516.5,z])
    u,v,w = np.einsum("ij,jn->in",r,pts)+t[:,None]
    px = np.rint(517.3*u/w+318.6).astype(int)
    py = np.rint(516.5*v/w+255.3).astype(int)
    ok = (px>=0)&(px<640)&(py>=0)&(py<480)&(w>0)
    zbuf = np.full(old.shape,65535,np.uint16)
    np.minimum.at(zbuf,(py[ok],px[ok]),np.rint(w[ok]).clip(0,32767).astype(np.uint16))
    zbuf[zbuf==65535] = 0
    return zbuf


def run(out):
    seq = sorted(frames(),key=lambda e:e[0])
    rot,trans = poses(np.array([s for s,_ in seq]))
    assert np.array_equal(warp(seq[0][1],np.eye(3),np.zeros(3)),seq[0][1])
    with (out/"motion.csv").open("w",newline="") as f:
        w = csv.writer(f)
        w.writerow(["stamp","clear","min_go","min_stop","zeros_go","zeros_stop","old_go","old_stop","warp_go","warp_stop"])
        for i,(stamp,z) in enumerate(seq[1:],1):
            old = seq[i-1][1]
            qs = list(probes(z,str(stamp),"near",64))
            gt = np.array([oracle(z,q)>q.reach for q in qs])
            moved = warp(old,rot[i].T@rot[i-1],rot[i].T@(trans[i-1]-trans[i]))
            row = [stamp,gt.sum()]
            for m in ("min4","zeros","old","warp"):
                if m in ("min4","zeros"):
                    work = plan(qs,build(old,m),m)
                    a = np.array([decide(q,v,tile_reader(z))[0] for q,v in zip(qs,work)])
                else:
                    a = np.array([oracle(old if m=="old" else moved,q)>q.reach for q in qs])
                row.extend([(a&~gt).sum(),(~a&gt).sum()])
            w.writerow(row)


if __name__=="__main__":
    run(Path(sys.argv[1] if len(sys.argv)>1 else "expanded"))
