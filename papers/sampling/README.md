# Selective feedback and exploration in depth sampling

[Revised manuscript](revision/paper.pdf) · [New experiments](revision/README.md) · [Review record](../../docs/revisions.md)

The guide below describes the archived study at `0e92284`.

[Technical report](../../study/sampling.pdf)

Does random feedback improve reconstruction when each policy can read only 24 of 192 depth tiles per frame? Table 2 shows an advantage with extra labels. Table 3 tests whether it survives a fixed budget. Lower loss is better. The scorer caps absolute error at 500 mm and divides by 500. A validity mismatch costs one, and two missing values cost zero.

## Table 3. Exploration at equal sensing cost

The [V52 protocol](../../study/V52.md) starts each of six TUM Freiburg 1 recordings with a full frame. Each policy then makes 400 choices before seeing the current frame. Only the selected tiles update its cache and training data. See the [archive list](../../study/volume_results/v52/archives.json) and [frame manifest](../../study/volume_results/v52/inputs.csv).

1. Find `uniform8` in [overall.csv](../../study/volume_results/v52/overall.csv). Choosing 16 tiles greedily and eight at random raised mean loss to 0.20308, against 0.19936 for greedy and 0.20002 for cycling. `stale32` fell from 6.88% to 2.39% versus greedy. The table's peak age is `worst_age`, the maximum across runs, not the mean `peak`.
2. Read [paired.csv](../../study/volume_results/v52/paired.csv) as `uniform8` loss minus each baseline. Negative values favor exploration. It beat greedy on three recordings and cycling on two. Only `floor` has two negative entries. The primary test required both wins on every recording and failed.
3. Trace each mean through [recordings](../../study/volume_results/v52/summary.csv) to [individual runs](../../study/volume_results/v52/runs.csv). Average the eight seeds for each stochastic policy within a recording, then weight recordings equally. `oldest12` had the lowest mean loss, 0.19351, but lost to greedy on `rpy` and `360`. This comparison was descriptive.

[Input preparation](../../study/v52_inputs.py), [policy replay](../../study/v52.py), and the [independent audit](../../study/v52_audit.py) cover the same frames. Refreshing a tile changes both the image and future labels. The camera follows a recorded path, so this experiment cannot isolate label selection or predict how motion would change the observations.

## Tables 1 and 2. Earlier experiments

| Table | Comparison and result | Protocol, data, and code |
| --- | --- | --- |
| 1. V28 and V31 | On frames 0 through 159, greedy missed the 5% improvement target on all four movies. On `sitting_xyz` it never revisited 123 tiles. After a reset at frame 160, reserving 12 slots for the oldest tiles beat cycling on every suffix but lost to greedy on `walking_xyz`. | [Protocol](../../study/MOTION.md). Compare `learn` with `cyclic` in [V28](../../study/volume_results/motion_blocks/summary.csv). Filter [V31](../../study/volume_results/coverage_check/summary.csv) by `start=160` for the suffixes. [V28 code](../../study/motion_blocks.py), [V31 code](../../study/coverage_check.py). |
| 2. V43 | Random labels reduced one-step loss in all 16 runs per movie on the same greedy cache. Scoring starts at frame 2. The extra reads train a second model whose choices never change the next cache. | [Protocol](../../study/V43.md), [movie means and ranges](../../study/volume_results/v43/summary.csv), [runs](../../study/volume_results/v43/runs.csv), [code](../../study/v43.py). |

## Reproduce the comparison

[Experiment commands](experiment.py) · [Manuscript source](../../study/sampling.typ)

Run these commands from the repository root. See [data access](../../docs/data.md) and [requirements and reproduction steps](../../docs/reproduction.md) first. `reproduce sampling` covers V52. Tables 1 and 2 use separate historical experiments.

```sh
python research.py check sampling
python research.py fetch sampling
python research.py reproduce sampling
python research.py build sampling
```
