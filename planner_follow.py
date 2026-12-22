import csv
from pathlib import Path

from planner_audit import audit
from planner_data import ROOT, SITES, prepare
from planner_run import measure, save, summarize


def run(out, reps=7):
    sites = SITES.copy()
    for variant in ("home", "unknown"):
        for s in SITES[1:]:
            prepare(s, variant)
            sites.append(s + "_" + variant)
    out.mkdir(parents=True, exist_ok=True)
    rows = measure(out, reps, sites, "follow")
    summarize(rows, out)
    records = []
    epochs = []
    windows = []
    for site in sites:
        a, b = audit(site)
        epochs.extend(a)
        windows.extend(b)
        for w in b:
            name = f"{site}_{w['first']}_{w['planner']}"
            with (ROOT / (name + ".profile")).open() as f:
                profile = list(
                    csv.DictReader(
                        f,
                        fieldnames=[
                            "site",
                            "first",
                            "planner",
                            "epoch",
                            "mode",
                            "update_ns",
                            "search_ns",
                            "builds",
                            "queries",
                        ],
                    )
                )
            records.extend(profile)
            data = [
                r
                for r in a
                if r["first"] == w["first"] and r["planner"] == w["planner"]
            ]
            for r in profile:
                x = data[int(r["epoch"])]
                assert x["queries"] == int(r["queries"])
                label = {"blank": "reset", "signed": "repair", "word": "keep"}.get(
                    r["mode"]
                )
                if label:
                    assert int(r["builds"]) == x[label], (r, x)
    save(out / "profile.csv", records)
    save(out / "epochs.csv", epochs)
    save(out / "oracle.csv", windows)
    for site in sites:
        with (out / "summary.csv").open() as f:
            g = [
                r
                for r in csv.DictReader(f)
                if r["site"] == site and r["planner"] == "astar"
            ]
        print(
            site,
            g[0]["solved"],
            [(r["mode"], int(r["build"]), round(float(r["median_ms"]), 3)) for r in g],
            flush=True,
        )


if __name__ == "__main__":
    run(Path("rerun/planner/follow"))
