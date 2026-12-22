import argparse
import csv
import gzip
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scenes import files, load, oracle, probes
from memory import METHODS, EXTRA, build, decide, plan, tile_reader


def run(args):
    p, out = args
    scene = p.parent.name
    group = p.parent.parent.name
    family = scene.rsplit("_", 1)[0] if group == "eth" else ("Sword" if scene.startswith("Sword") else scene)
    depth = load(p)
    read = tile_reader(depth)
    rows = []
    for split in ("near", "far"):
        qs = list(probes(depth, scene, split))
        truth = [oracle(depth, q) for q in qs]
        table = {}
        for m in METHODS+EXTRA:
            index = build(depth, m)
            if index is not None:
                assert index.nbytes == depth.size//32
            for order in (("risk", "distance") if m in ("min4", "adaptive") else ("risk",)):
                work = plan(qs, index, m, order)
                counts = []
                for q, w, target in zip(qs, work, truth):
                    a, n = decide(q, w, read)
                    assert a == (target > q.reach), (p, m, q, a, target, w)
                    counts.append(n)
                table[m if order == "risk" else m+"_dist"] = counts
        assert np.all(np.array(table["adaptive"]) <= table["min4"])
        assert np.all(np.array(table["zeros"]) <= table["adaptive"])
        for j, (q, t, w) in enumerate(zip(qs, truth, work)):
            rows.append([group, family, scene, split, j, q.y, q.x, q.radius, q.reach, t,
                         int(t>q.reach), depth.size//256, w.indexed, *[v[j] for v in table.values()]])
    with gzip.open(out / (scene+".csv.gz"), "wt", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["corpus","family","scene","split","i","y","x","r","reach","min","clear",
                         "global","roi",*table.keys()])
        writer.writerows(rows)
    return scene, len(rows), len(table)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    out = args.out/"raw"
    out.mkdir(exist_ok=True, parents=True)
    paths = files()
    assert len(paths) == 50
    with ProcessPoolExecutor(args.jobs) as pool:
        completed = list(pool.map(run, [(p, out) for p in paths]))
    print(len(completed), "images", sum(s for _,s,_ in completed), "queries",
          sum(s*m for _,s,m in completed), "matched decisions")
