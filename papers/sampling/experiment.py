"""Rebuild V52 from the locked PNGs, then audit the new traces."""

from research_tools.replay import Run


def reproduce(files):
    references = tuple(
        "volume_results/" + folder + "/inputs.csv"
        for folder in ("motion_blocks", "coverage_check", "voxel_service", "v52")
    )
    run = Run("sampling", files, (*references, "volume_results/v52/archives.json"))
    run.python("v52_inputs.py", "freeze")
    run.python("v52.py", "output/v52")
    run.match("v52", {"inputs.csv", "archives.json"})
    run.python("v52_audit.py", "output/v52")
    run.finish()
