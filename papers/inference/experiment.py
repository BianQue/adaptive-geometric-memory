"""Recreate paired pursuit, scale effects and independently trained priors."""

from research_tools.replay import Run


def reproduce(files):
    run = Run("inference", files, ())
    run.python("v50.py", "output/v50")
    run.python("v50_stats.py", "output/v50")
    run.match("v50", {"audit.txt", "README.md"})
    run.python("v50_audit.py", "output/v50")
    run.python("v37.py", "output/v37")
    run.match("v37")
    run.python("v37_audit.py", "output/v37")
    run.python("v41.py", "output/v37/episodes.csv", "output/v41")
    run.match("v41")
    for label, module in [("v44", "mekf"), ("v46", "mekf"), ("v47", "replay")]:
        run.python(
            f"{label}.py", f"output/{label}", f"upstream/feedforward/{module}.py"
        )
        run.match(label)
        run.python(
            "v46.py" if label == "v46" else f"{label}_audit.py", f"output/{label}"
        )
    run.finish()
