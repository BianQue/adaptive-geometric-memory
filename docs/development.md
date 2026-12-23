# Develop and release the research workflows

The top level separates paper workflows from a frozen scientific record. New code belongs outside `study/`.

| Directory | Responsibility |
| --- | --- |
| [papers](../papers/) | Each study has a reader guide, evidence links and an `experiment.py` with the actual reproduction sequence. |
| [research_tools](../research_tools/) | Shared archive verification, input handling, working copies, comparison rules, numerical checks and typesetting. |
| [environments](../environments/) | Pinned dependencies. Inference, Control and Sampling share a numerical stack. |
| [study](../study/) | Original code, protocols, results, manuscripts and third-party files at `0e92284`. Keep all 706 files together. |
| [tests](../tests/) | Offline checks for document links, clean execution and rejection of missing or altered inputs. |
| `data/` and `rerun/` | Local downloads and separate workspaces. Neither belongs in a release. |

## Verify a change

Run from the repository root with Python 3.12. The first two commands need no installed packages.

```sh
python -S research.py check all
python -S -m unittest discover -s tests -v
python research.py build all
```

Run the affected `reproduce` command before modifying a claim or workflow. The [GitHub workflow](../.github/workflows/research.yml) runs offline checks on Linux and compares the papers on Windows. Full CPU replays are opt-in through the workflow's `experiment` selector because they can download gigabytes of sensor data.

A baseline update requires a new scientific revision and an explicit review. Do not regenerate checksums to accommodate a failed comparison. To compare the historical tree in a clone containing the original commit, check that `git rev-parse HEAD:study` and `git rev-parse "0e92284^{tree}"` both produce `02092846b3851a59fc5d3cbad1a2d8242b283057`. An extracted bundle uses [SHA-256](baseline.sha256) instead.

## Create a review copy

Use a clean, committed checkout. Check that `git status --short` is empty. Run:

```sh
git archive --format=zip --output=geometric-memory-review.zip HEAD
```

Extract the ZIP into an empty directory. Repeat the offline commands there. The archive contains the committed sources and results. It excludes the local virtual environment and sensor inputs. Record the commit and ZIP digest when sharing a copy. The original [research decisions](../study/decisions.tsv) are separate from the [migration log](migration.tsv).
