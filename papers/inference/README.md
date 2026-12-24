# Does online adaptation actually help?

[Revised manuscript](revision/paper.pdf) · [New experiments](revision/README.md) · [Review record](../../docs/revisions.md)

The guide below describes the archived study at `0e92284`.

[Main paper](../../study/inference.pdf) and [supplement with the study index](../../study/inference_supplement.pdf)

Freezing stops parameter updates after a shared history. Both controllers still observe, update their state, and replan. The sham repeats the comparison without changing the dynamics. Subtracting the sham gain asks how much the shift changes the value of updating. The experiment fixes the switch time, so it does not test change detection.

## When does the latest label beat retrieval?

Start with the table on unrestricted retrieval. The [V50 protocol](../../study/V50.md) pairs 64 target streams within each of 20 independent training blocks. At tick 64 the policies branch from the same weights and cart state. Both learning rules take one gradient step per tick. They differ in which mature label they use.

1. In [episodes.csv](../../study/volume_results/v50/episodes.csv), subtract `nearest` from `latest` to get the retrieval gain `G` in millimeters. Positive values favor retrieval. For the table's first column of gains, subtract `nearest` from `freeze` instead.
2. In [blocks.csv](../../study/volume_results/v50/blocks.csv), `D_slow` equals `G_slow - G_sham`. In [tests.csv](../../study/volume_results/v50/tests.csv), `D_slow` and `D_fast` average -2.79 and -3.93 mm. Both fell below zero in all 20 blocks and passed the corrected sign tests. The intervals describe means. The tests count signs across fits.
3. Check `G_sham` and `D_half_slow` before claiming a reversal. Retrieval won in only 14 sham blocks, and its gain fell in only six blocks under the half slowdown. Neither met the required 17 of 20. Restricting retrieval to the last 12 mature examples reduced both full declines. The [label ages](../../study/volume_results/v50/ages.csv) describe different examples, so the comparison cannot isolate age alone.

Follow the [replay](../../study/v50.py), [block calculations](../../study/v50_stats.py), and [independent audit](../../study/v50_audit.py) to reconstruct the table.

## Earlier figures and tables

| Main text | What to compare | Protocol, data, and code |
| --- | --- | --- |
| Figure 1 and coefficient updates | The autoregression beat constant velocity on whole runs. On fresh layouts with a shared approach, continuing versus freezing placed 12 versus 14 loads in A and 11 versus 17 in B. The benefit test failed. | [V27 and V33 protocol](../../study/MOTION.md). Compare [whole policies](../../study/volume_results/motion_learn/summary.csv) with [matched histories](../../study/volume_results/motion_prefix/summary.csv). A is `novel`, B is `reversed`. [V27 code](../../study/motion_learn.py), [V33 code](../../study/motion_prefix.py). |
| Common driver, pursuit, and Figure 2 | The reservoir gain was clear only in B. In pursuit the sham-adjusted gain ranked fast higher in millimeters but slow higher in relative terms. V41 reuses V37 trajectories. | [V35](../../study/V35.md), [placements](../../study/volume_results/v35/summary.csv), [code](../../study/v35.py). [V37](../../study/V37.md), [contrasts](../../study/volume_results/v37/contrasts.csv), [code](../../study/v37.py). [V41 scales](../../study/volume_results/v41/effects.csv), [analysis](../../study/v41.py). |
| Neural updates and refits | Separate the single prior from eight independent refits. Both shifted gains and both interactions were positive in every refit. The [tolerance analysis](../../study/volume_results/decision_cost/tolerance.csv) uses illustrative thresholds chosen afterwards. | [V44](../../study/V44.md), [effects](../../study/volume_results/v44/scale/effects.csv), [code](../../study/v44.py). [V46](../../study/V46.md), [blocks](../../study/volume_results/v46/blocks.csv), [tests](../../study/volume_results/v46/tests.csv), [code](../../study/v46.py). |
| First retrieval comparison | Neither comparison passed all four bounds. Compare the freeze and recent baselines separately. V50 uses new fits. | [V47](../../study/V47.md), [effects](../../study/volume_results/v47/scale/effects.csv), [code](../../study/v47.py). |
| Recorded depth | The fixed prior failed the requirement for positive effects on all four recordings. Omitting `walking_xyz` reversed both mean interactions. Playback speed changed artificially. | [V49](../../study/V49.md), [recording effects](../../study/volume_results/v49/effects.csv), [omission analysis](../../study/volume_results/depth_influence/omitted.csv), [code](../../study/v49.py). |

## Reproduce the comparison

[Experiment commands](experiment.py) · [Manuscript source](../../study/inference.typ)

Run these commands from the repository root. See [data access](../../docs/data.md) and [requirements and reproduction steps](../../docs/reproduction.md). `reproduce inference` regenerates V37, V41, V44, V46, V47, and V50. The Control workflow also computes the retrospective tolerance analysis from archived V46 blocks. The [historical studies](../../docs/archive.md) have separate instructions.

```sh
python research.py check inference
python research.py reproduce inference
python research.py build inference
```
