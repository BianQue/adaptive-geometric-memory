# Verification of the reorganized project

The baseline is `0e922844e782621f624b8d4630b02acda053835a`. The [migration log](migration.tsv) records the design and checks. The original [study tree](../study/) has the same Git tree ID as that commit. The [file manifest](baseline.sha256) also works without Git.

## What ran

The reference run used a fresh Python 3.12.12 environment on Windows x86-64. The CPU training package was PyTorch 2.8.0+cpu. Existing package caches were allowed. Input archives were checked before use. The run did not use a previous `PYTHONPATH` or decoded depth arrays. A separate installation from the pinned files passed `uv pip check` with 29 packages.

| Workflow | Direct verification | Execution record |
| --- | --- | --- |
| Inference | Regenerated 34 files across V37, V41, V44, V46, V47 and V50. Refit the eight V46 and twenty V50 blocks. The V50 audit reconstructed 25,600 trajectories and 1,977,600 label choices. | [Commands and package versions](receipts/inference.json) |
| Control | Regenerated 13 files across V42, V45, V51, V53 and the retrospective costs. Checked 76 layers and 60,000 scan decisions. Recomputed statistics from 9,600 archived replies. | [Commands and package versions](receipts/control.json) |
| Sampling | Decoded 2,406 original PNGs. Matched 11 outputs and independently checked 64,800 decisions and 1,555,200 residuals. The primary exploration criterion failed again. | [Commands and package versions](receipts/sampling.json) |
| Manuscripts | Compiled the three papers and two supplements without pre-existing PDFs in the build directories. All 39 pages matched the originals in size, text and rendered pixels. | [Comparison code](../research_tools/typeset.py) |

`reproduce` compares plain tables byte for byte. It compares NPZ contents by key, type and array value. An independent reconstruction can use different precision. The V50 audit reported one double precision near tie and a maximum loss difference of 0.00711 mm, below the [0.02 mm limit](../study/V50.md). This does not relax the exact array comparison.

## Checks on the review copy

A `git archive` export of `e4205af` contained 739 tracked files and no raw downloads, environment, or run directories. After extraction outside Git, the offline comparisons, all four [release tests](../tests/test_release.py), five PDF builds, and a full copy of the 706 historical files passed. The scripts in the export matched those used in the numerical runs. The offline tests reject a changed observation, missing recording, corrupt download and modified study source. The tests check local document paths, not the availability of external links.

The three reference receipts above used the combined environment. Inference and Sampling ran in a separate candidate directory. The initial Control run used the main checkout with a fresh working directory. An automated reviewer repeated Control in a clean copy using [only NumPy, SciPy and psutil](receipts/control-minimal.json). All 13 regenerated files matched the first run byte for byte. As a separate dependency check, four fresh environments were installed from the per-task files with `uv`. All passed dependency resolution and compatibility checks. The Inference-only environment ran the full V50 saved-history audit. The separate Control and Sampling installations imported their experiment modules and checked their downloads. The paper-only installation rebuilt and compared all five PDFs. These checks do not claim four new end-to-end runs. The hosted CI jobs have not been executed as part of this local verification.

## Limits

The six TUM archives came from verified local downloads. The new fetcher also retrieved the Bonn ZIP in an empty data directory. A new recording, a different CPU, or a different operating system can give different results. A replay of host timestamps does not demonstrate real-time performance on a new machine. The paper build reuses archived figures. Historical studies outside the table were integrity checked but not all rerun. The checks are internal software verification, not external human reproduction, hardware validation or journal acceptance.
