"""Check joint reachability, replay host receipts and reconstruct scan decisions."""

from research_tools.archive import RESULTS
from research_tools.replay import Run, compare


def reproduce(files):
    run = Run(
        "control",
        files,
        ("volume_results/v53/ticks.csv", "volume_results/v34/", "volume_results/v46/"),
    )
    run.python("v45.py", "volume_results/v45")
    compare(RESULTS / "v45", run.work / "volume_results/v45")
    run.python("v51.py", "output/v51")
    run.match("v51", {"decisions.tsv"})
    run.python("v51_check.py", "output/v51")
    run.python("v53.py", "volume_results/v53", "output/v53")
    run.match("v53", {"system.csv", "ticks.csv"})
    run.python("v42.py", "volume_results/v42")
    compare(RESULTS / "v42", run.work / "volume_results/v42")
    run.python("v42_audit.py", "volume_results/v42")
    run.python("decision_cost.py", "output/decision_cost")
    run.match("decision_cost")
    run.finish()
