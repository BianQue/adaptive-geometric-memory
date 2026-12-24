"""Research archive entry point. Each command runs relative to this file."""

import argparse
import sys

from papers.control import experiment as control
from papers.inference import experiment as inference
from papers.sampling import experiment as sampling
from research_tools import headlines
from research_tools.archive import RESULTS, prepare_data, verify_study, workspace

PAPERS = {"inference": inference, "control": control, "sampling": sampling}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action, description in [
        (
            "manuscript",
            "Build the revised manuscript in a fresh directory and check the released PDF",
        ),
        ("revision", "Rerun the new protocols and compare all evidence tables"),
        ("check", "Verify the archive and recompute headline comparisons offline"),
        ("build", "Compile papers and compare each page with the archived PDFs"),
        ("reproduce", "Regenerate core study results and run independent audits"),
    ]:
        commands.add_parser(action, help=description).add_argument(
            "paper", choices=[*PAPERS, "all"]
        )
    commands.add_parser(
        "fetch", help="Download missing datasets and verify checksums"
    ).add_argument("paper", choices=["control", "sampling", "all"])
    commands.add_parser(
        "archive", help="Create an isolated copy for historical commands"
    )
    args = parser.parse_args()
    if not __debug__:
        parser.error("Enable Python assertions. Remove -O or PYTHONOPTIMIZE.")
    files = verify_study()
    if args.command == "archive":
        workspace("archive", files)
        return
    for paper in PAPERS if args.paper == "all" else [args.paper]:
        if args.command == "check":
            headlines.check(paper, RESULTS)
        elif args.command == "manuscript":
            from research_tools.typeset import manuscript

            manuscript(paper)
        elif args.command == "revision":
            from research_tools.revision import reproduce

            reproduce(paper, files)
        elif args.command == "fetch":
            prepare_data(paper, fetch=True)
        elif args.command == "build":
            from research_tools.typeset import build

            build(paper, files)
        else:
            PAPERS[paper].reproduce(files)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, ImportError) as error:
        sys.exit(f"ERROR: {error}")
