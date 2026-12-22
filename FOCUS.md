# Reproduce the focused comparison

The three review copies have byte-identical counterparts at `9a66905`. The new main texts are [Inference](inference.pdf) and [Control](control.pdf), with [inference](inference_supplement.pdf) and [control](control_supplement.pdf) supplements. [Sampling](sampling.pdf) is a technical report. Local commits establish within-repository ordering only. No study constitutes external replication, hardware certification or a journal submission.

| Question | Lock and unit | Decision and evidence |
|---|---|---|
| Does retrieval lose ground after the shift? | [831fe75](V50.md), 20 separate fits and 64 paired target streams per fit | [Both full shifts passed](volume_results/v50/tests.csv). Superiority in sham and the half slowdown did not. [Label ages](volume_results/v50/ages.csv), [audit](volume_results/v50/audit.txt). |
| Can a tag abstraction exclude positions? | [95a75af](V51.md), 76 layers across four deterministic finite cases | [No missed triples](volume_results/v51/summary.csv). It rules out many impossible positions, but admits enormous numbers of spurious tag combinations. |
| Does the ordering survive removing both whole-map assemblies? | [06d9603](V53.md), five repeated host layouts, two passes | [Direct extraction](volume_results/v53/summary.csv). Median end-to-end time is in ms, all seven stage medians in microseconds. Same positions. No rollback occurred; no hardware inference. |
| Does every different direction incur a cost? | Exploratory reuse of V42 | [Commands](volume_results/decision_cost/commands.csv), [regret](volume_results/decision_cost/regret.csv). A stop forgoes the best available prefix. A direction tied on that proxy may differ in other respects. |
| Is the mean gain large enough to matter? | Exploratory reuse of V46 | [Tolerance curves](volume_results/decision_cost/tolerance.csv). The operator has not specified a minimum important change. Thresholds are sensitivity examples, not device requirements. |
| Does exploration improve reconstruction under a fixed budget? | [782eb01](V52.md), [six frozen inputs](volume_results/v52/archives.json) at `55a9412` | Choosing 16 tiles greedily and eight at random reduced loss on three of six recordings against greedy and two against cycling. The joint test failed. [Paired differences](volume_results/v52/paired.csv), [age and error](volume_results/v52/overall.csv). |

## Independent replay from the archive

Use the environment in [ATTRIBUTION.md](ATTRIBUTION.md), including PyTorch 2.8.0+cpu for training. Restore `data/planner/2dslam.zip` as in [REVISION.md](REVISION.md). TUM Freiburg 1 recordings are obtained directly from the benchmark provider. The original movies are excluded from the distribution. Use the same filesystem for recordings and scratch space. With a checkout or extracted release run:

```sh
python v52_inputs.py fetch
python release.py
python focus_verify.py --train
```

The locked inputs cover 2,406 Freiburg 1 depth frames, including initialization. Every autonomous run has 400 decisions and 24 distinct reveals per decision. The check counts 1,555,200 training labels, not independent observations.

The full check extracts the bundle, links the sensor inputs locally, retrains all 20 neural priors, reruns the selection policies, compares each trace array and deterministic CSV, checks the exact and abstract layers, reconstructs 9,600 scheduled responses and renders all articles. Omitting `--train` audits the saved learning histories and tile traces without refitting. Use `--core` only to skip the new RGB-D inputs; it does not verify sampling. The logged host trial can be repeated with `python v53.py rerun/my-new-host` to a fresh destination. That measures a new host run, not the original timestamps. Prior replication instructions remain in [ATTRIBUTION.md](ATTRIBUTION.md).

The full map vs demand vs local paths use the same transform routine, output bounds, digest, central proposal and receipt rule. `validate` includes preparation, `update` includes cache writes, `assembly` is the contiguous square, and `query` includes the digest. `queue` is nominal due to worker start. The experiment is an ordinary concurrent Windows run. Background load was not controlled. The randomized within-run comparison cannot isolate the effect of removing a copy across two historical runs.
