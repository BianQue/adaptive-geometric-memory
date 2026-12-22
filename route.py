import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import numpy as np
from board import trial, setup, plan, scale


def footprint(qs, legal):
    first = []
    for i in range(0,40,5):
        for j in range(i,i+5):
            if legal[j]:
                first.append(scale(qs[j],8))
                break
    if not first:
        return 0.
    keys = [key for w in plan(first,None,"local") for key in w.tiles]
    return len(set(keys))/len(keys)


def penalty(rows):
    return sum((r[4]>=0)-2*int(r[5]) for r in rows)


def train(out):
    data = {}
    with (out/"board.csv").open() as f:
        for r in csv.DictReader(f):
            key = int(r["seed"]),r["kind"]
            scores = data.setdefault(key,{"uniform":0,"summary":0})
            if r["method"] in scores:
                scores[r["method"]] += (int(r["pick"])>=0)-2*int(r["hit"])
    features = [(footprint(*setup(*k)[-2:]),s["summary"],s["uniform"]) for k,s in data.items()]
    cut = max(sorted(set([0.,1.]+[x for x,_,_ in features])),
              key=lambda t: sum(a if x<=t else b for x,a,b in features))
    print("fitted distinct ratio", cut,flush=True)
    return cut


def evaluate(job):
    seed,kind,shift,cut = job
    f = footprint(*setup(seed,kind,shift)[-2:])
    choice = "summary" if f<=cut else "uniform"
    single = list(trial(seed,kind,shift,only=[choice]))
    both = list(trial(seed,kind,shift,only=["summary","uniform"]))
    assert single == [r for r in both if r[3]==choice]
    result = [seed,kind,shift,f,cut,choice]
    for name in ["summary","uniform",choice]:
        rows = [r for r in both if r[3]==name]
        assert len(rows)==8
        hits = sum(int(r[5]) for r in rows)
        result.extend([penalty(rows)+hits,hits,rows[-1][8]])
    return result


if __name__=="__main__":
    out = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
    cut = train(out)
    jobs = [(i,k,s,cut) for k,s in [("cluster","base"),("uniform","base"),
            ("mixed","base"),("mixed","sliver")] for i in range(92001,92129)]
    with ProcessPoolExecutor(5) as pool, (out/"route.csv").open("w",newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["seed","kind","shift","fraction","cut","choice"]+
                    [m+"_"+v for m in ("summary","uniform","route") for v in ("success","hit","samples")])
        for row in pool.map(evaluate,jobs,chunksize=4):
            wr.writerow(row)
