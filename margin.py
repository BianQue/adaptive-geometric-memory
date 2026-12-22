import csv
from pathlib import Path
import sys
from board import trial

out = Path(sys.argv[1] if len(sys.argv)>1 else "expanded")
with (out/"margin.csv").open("w", newline="") as f, (out/"route.csv").open() as source:
    w = csv.writer(f)
    w.writerow("seed kind success hit routed_success routed_hit".split())
    for row in csv.DictReader(source):
        if row["shift"]!="base":
            continue
        events = list(trial(int(row["seed"]),row["kind"],"base",only=["uniform1"]))
        success = sum(int(r[4]>=0 and not r[5]) for r in events)
        hit = sum(int(r[5]) for r in events)
        used = row["choice"]=="uniform"
        w.writerow([row["seed"],row["kind"],success,hit,success if used else row["summary_success"],
                    hit if used else row["summary_hit"]])
