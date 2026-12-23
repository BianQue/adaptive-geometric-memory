import csv
from pathlib import Path
import sys
from board import trial

out = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
with (out/"stress.csv").open("w",newline="") as f:
    wr = csv.writer(f)
    wr.writerow("shift seed kind step method pick hit possible exhausted samples payload".split())
    for shift in ("base","sliver","bias"):
        for seed in range(83001,83065):
            for kind in ("cluster","uniform"):
                for row in trial(seed,kind,shift):
                    wr.writerow([shift,*row])
