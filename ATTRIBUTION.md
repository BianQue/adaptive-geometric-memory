# Reproducing V41–49

The reviewed PDFs match commit `35fc9e6` byte for byte. The papers are research drafts. Local method locks document order; these are sequential internal experiments, not external preregistrations. Results are conditional on the tested populations. No shared seed is an independent extra observation. There is no hardware actuation or external human replication here.

| Study | Design or lock | Outcome and evidence |
|---|---|---|
| V41 | Exploratory, V37 reused | Reservoir interaction is larger for fast in mm, slow in relative units. Matching removes 30/64 on each side. [Scales](volume_results/v41/effects.csv) and [support](volume_results/v41/support.csv). |
| V42 | [fbb4026](V42.md), reused V34 | At width four, 1,985/3,255 delivered choices disagree with fresh; six local sectors suffice. [Service](volume_results/v42/summary.csv). |
| V43 | [5e13374](V43.md), reused V28 | Privileged feedback improves the one-step score in all four movies. [Label intervention](volume_results/v43/summary.csv). |
| V44 | [5e13374](V44.md), 96 new targets | All four absolute and relative checks passed for the upstream solver with one trained prior. [Effects](volume_results/v44/scale/effects.csv). |
| V45 | [Constructed diagnostic](V45.md), exploratory | A forced mask misses reachable positions with every service budget. [Witnesses](volume_results/v45/witness.csv). |
| V46 | [3954bde](V46.md), 8 new blocks | Four comparisons positive in every independently retrained block. [Block results](volume_results/v46/blocks.csv). |
| V47 | [926dab1](V47.md), 96 new targets | Both gates failed for upstream similarity replay. [Effects](volume_results/v47/scale/effects.csv) and [label ages](volume_results/v47/retrieval.csv). |
| V48 | [e80034b](V48.md), 5 new layouts | No late reply at any radius. Local faster on all 30 paired trial medians. [Host](volume_results/v48/system.csv), [summary](volume_results/v48/summary.csv), [raw timestamps](volume_results/v48/ticks.csv). |
| V49 | [cea8805](V49.md), four familiar TUM recordings | A synthetic playback intervention with the fixed V44 prior failed its all-recording transfer gate. [Effects](volume_results/v49/effects.csv), [input ages and error](volume_results/v49/summary.csv), post hoc [range](volume_results/depth_influence/support.csv) and [recording influence](volume_results/depth_influence/omitted.csv). |

## Rebuild from a checkout or extracted release

Use the project environment (Python 3.12.12, NumPy 2.5.5, SciPy 1.18.1, Pillow 13.0.0, Matplotlib 3.11.2, Typst 0.15.2, PyMuPDF, requests and psutil). For regeneration use PyTorch 2.8.0+cpu. The [upstream modules and MIT license](upstream/feedforward/SOURCE.md) are included and checked by digest. Use the previous [data instructions](SPLIT.md) to restore the four TUM RGB-D archives under `data/motion` and [V34 setup](REVISION.md) for `data/planner/2dslam.zip`. Original sensor archives are not redistributed. The verifier hardlinks those inputs locally and requires them on the same volume as the scratch directory.

```sh
python release.py
python attribution_verify.py --train
```

Omit `--train` to replay archived online fits with NumPy and reconstruct all summaries and maps without PyTorch. This uses the saved initialization, not a claim to check pretraining. With `--train` the verifier also refits all ten neural priors and compares arrays exactly on the reference stack. Other numerical backends may differ. Original host latency is verified from the recorded timestamps; to measure a different host run `python v48.py rerun/my-host` with a fresh directory. Keep that run separate from verification. Old protocols and the original combined paper remain available.

## Interpreting the archive

Each neural trace shares one exogenous target with its paired policies. V44 and V46 order the arms as continue, freeze; columns are forecast, acceleration, velocity, position. The frozen parameter vector is the continuing vector at tick 63. V47 orders arms as similarity, frozen, latest, and stores forecast and position plus the selected label arrival tick. Its `recent` rows use the generic `frozen_mm` field for the recency comparator. The `relative_pp` field is percent reduction in mean comparator loss for direct rows and percentage-point difference for interactions. Support matching is descriptive only. Do not reinterpret the V41 exploratory intervals as replacing V37. Timing trials use repeated layouts. V45 changes the observation and delivery schedule as a function of position. V43 keeps the logged sensor path and cache fixed, and requires extra reads.
