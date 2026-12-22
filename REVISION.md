# Reproduce the prospective recovery and adaptation studies

The PDFs reviewed at `30f66c5` match the two supplied attachments. Their SHA-256 digests are `b5522c4753685b8335d4aacfef2dde43b14470f2f576aa0b2e5b657fe3e15f69` (Control) and `c31026939f2547f0b6bf2e0dde40065779d3f385b9a56dd2707d18ed009fe8f8` (Inference). The original V1–26 manuscript remains in [manuscript.pdf](manuscript.pdf). The sampling supplement now stands alone in [sampling.pdf](sampling.pdf). [Decision record](decisions.tsv).

| Study | Lock | Unit and result |
|---|---|---|
| V34 | `5e69e0a`, `483a26e` | 75 nonoverlapping 16-scan windows, three familiar sites. All four phases met the recovery prediction with gated input. [Summary](volume_results/v34/summary.csv) |
| V35 | `1418f08` | 48 layouts, 1,872 episodes. No family cleared both shifts and both sham-adjusted gains plus the contact condition. [Tests](volume_results/v35/tests.csv) |
| V36 | `eb03294`, `693d1fc` | Five simulated layouts, two passes each, 3,200 calls. No late receipts and no rollbacks. Failed for lack of exposure. [Raw calls](volume_results/v36/ticks.csv) |
| V37 | `4c9ae9c` | 64 test targets, 1,152 trajectories. Reservoir fast pursuit passed both raw and sham-adjusted bounds, slow only raw. [Contrasts](volume_results/v37/contrasts.csv) |
| V38 | `b96c4fb`, `5f65eeb` | Archived V11, 512 perturbed vs 128 intact trajectories. Reachable commands improved the coverage of a simple box, but coverage was low. [Summary](volume_results/v38/summary.csv) |
| V39 | `312f75c`, `e25a177` | Splitting at quantizer boundaries exhausted the branch budget. Failed. [Summary](volume_results/v39/summary.csv) |
| V40 | `548840c` | Skip splitting on unanimous commands. Clustered coverage 1,033/4,666 and 289/1,089 of observed close ticks. Failed the half-coverage gate. [Summary](volume_results/v40/summary.csv) |

## Independent rerun

Use CPython 3.12, the pinned [volume environment](volume-requirements.txt), Rust and a filesystem supporting hard links. Run these commands from the extracted root, using the virtual environment interpreter with assertions enabled. The only external input for this round is the 2D laser archive from Kuang et al. [IR-MCL project data](https://www.ipb.uni-bonn.de/html/projects/kuang2023ral/2dslam.zip). `planner_data.read` downloads and checks that file against the archived digest. The public provider uses `train.json` and `test.json` within each site. Test scans are used for the new score; training vectors are examined only to audit overlaps. The windows have no time-duration interpretation. No image, downloaded zip or executable library is redistributed. Local scientific locks do not provide third-party preregistration.

```text
python -m pip install -r volume-requirements.txt
python -c "from planner_data import read; read('intel')"
python release.py
python revision_verify.py
```

The verifier checks the source bundle against files, extracts to a fresh directory, attaches only the matching `2dslam.zip`, rebuilds the Rust geometry library, regenerates deterministic data, compares decompressed CSV traces and numerical arrays, runs the separate model audits and retypesets all documents. Timings cannot be reproduced byte-for-byte. The verifier reconstructs the summary from original time stamps, compares every 7 × 7 answer field to direct point distances, checks actions, sequence and receipt cutoffs, and verifies paired paths when delivery masks coincide. `python dispatch.py rerun/new-dispatch` starts a separate, approximately 65-second timed run on the local computer. Use an unused path. Keep other work off that host when measuring. The original machine was not isolated, and the other research track was active. `cpu` is the process CPU clock difference; Windows resolution may quantize a short call to zero. `sent` is sender return, not receiver enqueue. `start-release` includes serialization and transport. `applied` measures software wake and actuation, not a hardware command. No OS trace identifies preemptions.

## Reading the limits

V34 certifies delivery against admitted sector values, which may no longer be fresh. `first=16` is censoring. The ungated and rollback columns `breach` and `median_slack` are comparisons to the inapplicable partial-service prediction, not theorem violations. In V38–40 the unit is a common precontact time step. A run enters the exposed count on the first recorded loss. The bound concerns the current position, not all earlier errors. Coverage is relative to the nominal replanning trajectory, conditional on the archived mask and free dynamics. Paths leaving the validity domain or reaching contact require a separate argument. Floating-point padding is not a formal proof of numerical soundness. A perturbation need not retain the original delivery schedule. V39 and V40 followed diagnostic feedback; they are exploratory.

The V35 and V37 contrasts are conditional on one readout training set each. Freezing leaves state estimation, lag or hidden-state updates and control active. The change time is an experimental input, not learned. Confidence procedures differ by task as specified in the [gantry](V35.md) and [pursuit](V37.md) protocols. Neither study supports pooling the two outcomes or inference about all forms of adaptation.

## Commissioning still required

No calibrated depth or actuation target was identified on the host. The next hardware test requires actual action-dependent views, a target scheduler and the actuator deadline from its interface. Fix them before timing. Capture releases, dispatch, preemption, completion, surviving writes, actuator acceptance and motion on a shared or calibrated timebase. Repeat the paired write-policy comparison on the target with a natural task load, and retain the no-exposure outcome if it occurs. The software period is not evidence of that platform's necessary deadline. See [physical protocol](PHYSICAL_PROTOCOL.md).
