import csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys
from board import trial


def simulate(job):
    cap, kind, seed = job
    return [[cap,*row] for row in trial(seed,kind,"cap",cap) if row[3]!="full"]


if __name__=="__main__":
    out = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
    jobs = [(side**2,k,s) for side in (256,384,512,640,768,1024)
            for k in ("cluster","uniform") for s in range(83001,83065)]
    with ProcessPoolExecutor(5) as pool, (out/"sweep.csv").open("w",newline="") as f:
        wr = csv.writer(f)
        wr.writerow("cap seed kind step method pick hit possible exhausted samples payload".split())
        for rows in pool.map(simulate,jobs,chunksize=4):
            wr.writerows(rows)
