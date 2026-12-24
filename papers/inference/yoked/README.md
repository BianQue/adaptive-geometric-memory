# Hold the distribution of replay ages fixed

The [protocol](protocol.md) and [6,400 stream outcomes](results/loss.csv) accompany the [Inference manuscript](../revision/paper.pdf). Use the [numeric environment](../../../environments/numeric.txt). From the root run `python research.py revision inference` or give the two scripts a fresh directory:

```sh
python papers/inference/yoked/run.py rerun/new-age
python papers/inference/yoked/audit.py rerun/new-age
```

Every row reports absolute tracking loss in mm. The three `rotate` columns use another stream's choice of index but the recipient's own example. Average the rotations before taking paired block means. The checker reconstructs the three rotations from the saved V50 selection sequences, then compares self and latest with the [original losses](../../../study/volume_results/v50/episodes.csv). The maximum discrepancy of 0.00711 mm is within the prespecified 0.02 mm threshold. The original choices and priors are fixed inputs, not fresh training draws.

Under full slowing, matching the query to its own history recovered 1.22 mm versus rotation, but still lost 1.86 mm to latest. Only slowing passed the directional test for matching. This diagnostic does not isolate the causal effect of age alone.

Commit `9cd19fb` records the written comparison before scoring. It does not contain the executable. The runner and checker were committed after the scores were available. This departs from the intended executable lock. Both use previously inspected inputs.
