import csv
import gzip
import sys
from pathlib import Path
from collections import defaultdict
import numpy as np
from memory import METHODS, EXTRA

ROOT = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
names = ("global","roi",*METHODS,*EXTRA,"min4_dist","adaptive_dist")

def mean_ci(x):
    rng = np.random.default_rng(229314)
    v = np.asarray(x)
    b = v[rng.integers(0,len(v),size=(10000,len(v)))].mean(axis=1)
    return v.mean(), *np.quantile(b, [.025,.975])

def write(name, rows):
    with (ROOT/name).open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=rows[0].keys())
        wr.writeheader()
        wr.writerows(rows)

def summarize():
    tables = defaultdict(list)
    for path in sorted((ROOT/"raw").glob("*.gz")):
        with gzip.open(path, "rt") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows)==1024
        for r in rows:
            tables[r["corpus"],r["split"]].append(r)
    results, sub, diffs = [], [], []
    for (c,s), rows in tables.items():
        groups, ix = np.unique([row["family"] for row in rows],return_inverse=True)
        d = {n:np.array([int(r[n]) for r in rows]) for n in (*names, "clear","min")}
        def aggregate(x):
            return np.bincount(ix,weights=x)/np.bincount(ix)
        m = {n:aggregate(d[n]) for n in names}
        for n in names:
            v = d[n]
            avg, low, high = mean_ci(m[n])
            results.append(dict(corpus=c,split=s,method=n,families=len(groups),queries=len(v),
                                family_mean=avg,lo=low,hi=high,query_mean=v.mean(),
                                mean_bytes=512*avg+(0 if n in ("local","global","roi") else 8*m["roi"].mean()),
                                p0=aggregate(v==0).mean(),p1=aggregate(v<=1).mean(),p2=aggregate(v<=2).mean(),
                                p4=aggregate(v<=4).mean(),nclear=d["clear"].sum(),unknown=(d["min"]==0).sum()))
            for label,f in [("clear",d["clear"]==1),("missing",d["min"]==0),
                            ("observed_stop",(d["min"]>0)&(d["clear"]==0))]:
                sub.append(dict(corpus=c,split=s,method=n,reason=label,count=f.sum(),query_mean=v[f].mean()))
        assert np.array_equal(d["adaptive"][d["clear"]==1],d["min4"][d["clear"]==1])
        for a in ("adaptive","zeros"):
            for b in (*METHODS[1:],*EXTRA):
                if a==b:
                    continue
                x,l,h = mean_ci(m[a]-m[b])
                diffs.append(dict(corpus=c,split=s,a=a,b=b,delta=x,lo=l,hi=h,
                                  reduction=1-m[a].mean()/m[b].mean(),wins=int((m[a]<m[b]).sum()),
                                  n=len(groups),worst_loo=max(np.delete(m[a]-m[b],i).mean() for i in range(len(groups)))))
    write("summary.csv", results)
    write("strata.csv", sub)
    write("contrasts.csv", diffs)


def physical():
    boards = np.genfromtxt(ROOT/"board.csv", delimiter=",", names=True, dtype=None, encoding="utf8")
    contacts = np.genfromtxt(ROOT/"contact.csv", delimiter=",", names=True, dtype=None, encoding="utf8")
    rows = []
    for (kind,alg), data in [(("kind","method"),boards),(("thin","guard"),contacts)]:
        for k in np.unique(data[kind]):
            for m in np.unique(data[alg]):
                r = data[(data[kind]==k) & (data[alg]==m)]
                last = r[r["step"]==r["step"].max()]
                go = r["pick"]>=0
                ok = go & (r["hit"]==0)
                rows.append(dict(test=kind,layout=k,method=m,n=len(r),go=go.sum(),hits=r["hit"].sum(),
                                 success=ok.sum(),possible=r["possible"].sum(),
                                 samples=last["samples"].mean() if alg=="method" else r["samples"].mean(),
                                 retained=last["payload"].mean() if alg=="method" else 0))
    write("physical.csv", rows)
    contrasts = []
    for k in ("cluster","uniform"):
        def task(m):
            r = boards[(boards["method"]==m)&(boards["kind"]==k)]
            return ((r["pick"]>=0) & (r["hit"]==0)).reshape(64,8).mean(1)
        for m in ("known","forget","uniform","full"):
            avg,lo,hi = mean_ci(task("summary")-task(m))
            contrasts.append(dict(layout=k,compare=m,delta=avg,lo=lo,hi=hi))
    write("board_contrasts.csv", contrasts)


def routing():
    rows = np.genfromtxt(ROOT/"route.csv",delimiter=",",names=True,dtype=None,encoding="utf8")
    d = rows[rows["shift"]=="base"]
    assert np.array_equal(d["seed"].reshape(3,128),np.tile(np.arange(92001,92129),(3,1)))
    contrasts = []
    for m in ("summary","uniform"):
        gain = d["route_success"]-d[m+"_success"]
        loss = d["route_hit"]-d[m+"_hit"]
        for label,v in [("utility",gain-loss),("success",gain),("hit",loss)]:
            avg,lo,hi = mean_ci(v.reshape(3,128).sum(0)/24)
            contrasts.append(dict(baseline=m,metric=label,total=v.sum(),delta=avg,lo=lo,hi=hi))
    write("routing_contrasts.csv",contrasts)


if __name__ == "__main__":
    summarize()
    physical()
    routing()
