# Adaptive geometric memory

What changes when a robot keeps information from an earlier decision? These studies isolate three choices: which example updates a predictor, which map updates survive a missed command, and which image regions provide the next training labels.

## Read the revised manuscripts

| Manuscript | What the experiment separates | Evidence and rerun instructions |
| --- | --- | --- |
| [Inference: When similar inputs carry obsolete labels](papers/inference/revision/paper.pdf) | A retrieval rule can beat frozen weights yet lose to the latest label. | [Hover](papers/inference/revision/README.md) and [matched label ages](papers/inference/yoked/README.md) |
| [Control: Reachability with retained repairs and bounded disturbance memory](papers/control/revision/paper.pdf) | Remembering two disturbances can tighten a position bound while increasing the record count beyond exact enumeration. | [Containment](papers/control/revision/README.md) and [warm-start recovery](papers/control/recovery/README.md) |
| [Sampling: Which observations should train a depth sampler?](papers/sampling/revision/paper.pdf) | A better decision on a common cache need not improve the history a policy creates. | [Paired policies and selective labels](papers/sampling/revision/README.md) |

See the [review record](docs/revisions.md) for the decision rules, failed hypotheses and limits of each claim. Use the [environment setup](docs/reproduction.md) with Python 3.12. To replay only one study, replace `all` by `inference`, `control` or `sampling`. Inference needs no download.

```sh
python research.py fetch all
python research.py revision all
python research.py manuscript all
```

## Archived studies at 0e92284

The commands `check`, `reproduce` and `build` below refer to the original studies. The revised articles draw on their evidence and introduce new protocols. Each has its own data and verification path.

| Research question | Manuscript | Follow the evidence |
| --- | --- | --- |
| Does fitting after a change help more than fitting without a change? | [Inference](study/inference.pdf) · [Supplement](study/inference_supplement.pdf) | [Training blocks, models and transfer](papers/inference/README.md) |
| Can motion change the pattern of missed commands? | [Control](study/control.pdf) · [Supplement](study/control_supplement.pdf) | [Reachable states, scan quality and timing](papers/control/README.md) |
| Does random exploration improve depth reconstruction at equal cost? | [Sampling, technical report](study/sampling.pdf) | [Recording-level comparisons](papers/sampling/README.md) |

These are research drafts. The evidence comes from simulation, recorded sensors and a software actuator. No external human replication or physical robot trial is reported.

## Check the reported numbers offline

Use Python 3.12 in the repository root. No packages, Git history, GPU or sensor downloads are required for this command.

```sh
python research.py check all
```

The check verifies all 706 files against the [baseline manifest](docs/baseline.sha256). It then recomputes the following comparisons from archived observations. It does not retrain models or run the simulator.

- **Inference.** Relative to an unchanged control, the gain from retrieving a similar example instead of using the latest label fell by 2.79 mm under full slowdown and 3.93 mm under full acceleration. Both declines appeared in [20 of 20 training blocks](study/volume_results/v50/blocks.csv). Retrieval won only 14 unchanged blocks, too few to establish a consistent reversal.
- **Control.** The [joint approximation](study/volume_results/v51/layers.csv) reported no omissions in 76 finite layers. On the grid it removed 76.88% of the excess position counts from ignoring cache state. All [9,600 recorded replies](study/volume_results/v53/ticks.csv) met 20 ms. These timings do not establish a safety benefit.
- **Sampling.** With 24 reads per frame, eight random choices reduced prolonged neglect but increased mean loss. The mixture beat greedy on [three of six recordings](study/volume_results/v52/paired.csv) and cyclic sampling on two. The primary test failed.

## Reproduce a study

Start with the [installation and reproduction guide](docs/reproduction.md). Each paper has an independent entry point. For example, after installing the Inference environment, run:

```sh
python research.py reproduce inference
```

This refits the models and compares new arrays and tables with the originals. Control needs a laser archive. Sampling needs six depth recordings. See [data sources, checksums and permissions](docs/data.md). To compile the manuscripts and compare each page with the saved PDFs, use `python research.py build all` in the paper environment.

## Inspect the records

- [Verification report](docs/verification.md) describes what was rerun, what was replayed, and what remains untested.
- [Archive guide](docs/archive.md) maps the original studies, method locks, and historical build commands. [Research decisions](study/decisions.tsv) and [review responses](study/REVIEW.md) include failed tests and corrections.
- [Project layout and development checks](docs/development.md) explain how to add work without changing the evidence.

When referring to these drafts, give the manuscript title, the study identifier and the exact repository revision. The archived research snapshot is `0e922844e782621f624b8d4630b02acda053835a`. The [upstream solver and replay buffer](study/upstream/feedforward/SOURCE.md) retain their [own license](study/upstream/feedforward/LICENSE). The project has no separate repository-wide license.
