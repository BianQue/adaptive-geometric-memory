# When similar inputs carry obsolete labels

[Read the revised PDF](paper.pdf). From the repository root, run `python research.py revision inference` to regenerate all revised evidence and `python research.py manuscript inference` to compare the rendered article. See the [setup and data requirements](../../../docs/revisions.md).

[Manuscript](paper.typ) · [Local protocol](protocol.md) · [All estimates and decisions](results/tests.csv)

In simulated hover, unrestricted nearest retrieval lost ground against the latest mature label when thrust efficiency changed. Both full declines exceeded their paired half declines in all 24 independent blocks. The nearest rule already lost in sham by 7.68 mm, so the planned reversal claim failed. Nearest still beat freezing by 236.34 mm after the full decrease and 114.45 mm after the full increase. These are effects on mean absolute height error under a scheduled intervention. The oracle knows the true increment. Its benefit does not establish how to infer that increment in flight.

## Reproduce from the repository root

Use Python 3.12.12 with NumPy 2.5.5 and SciPy 1.18.1, as in the [numeric environment](../../../environments/numeric.txt). The document uses the Python package `typst==0.15.2` and was checked on Windows with Arial and Libertinus Serif. No GPU, network, external data or previous model is needed for hover. Replace `python` with `rerun/clean-0e92284/locked/Scripts/python.exe` to use the local environment if present.

```sh
python -B papers/inference/revision/run.py rerun/inference-new/reproduction
python -B papers/inference/revision/audit.py rerun/inference-new/reproduction
python -B papers/inference/revision/audit.py papers/inference/revision/results
python -B -c "import typst; typst.compile('papers/inference/revision/paper.typ', root='.', output='rerun/inference-new/paper.pdf')"
```

`run.py OUT` requires a fresh directory. `audit.py OUT` reads an existing directory without writing to it. It rebuilds all four files from seeds and requires exact bytes, including line endings, row order and numeric formatting. Floating point or library differences across environments can fail this strict check. The audit also refits by a separate solver, checks 600 paths with scalar feedback and an independent search, and rebuilds paired contrasts, intervals and sign decisions. The scalar path check uses the stored coefficients after verifying them against the separate fit. The audit prints evidence integrity and the primary scientific decision separately. A failed hypothesis is a result. Corrupt evidence raises an error.

## Read the evidence

- [fits.csv](results/fits.csv) records 24 independent calibration seeds and fitted coefficients. Each fit starts 32 trials. The block, including its evaluation panel, is the inference unit.
- [trials.csv](results/trials.csv) contains 3,840 paired rows keyed by block, trial and case. Within a trial the five cases share a seed. `down15`, `down30`, `up15` and `up30` change efficiency by −0.15, −0.30, +0.15 and +0.30. `sham` leaves it unchanged. Suffixes `N L F C O` mean nearest, latest, frozen, capped and oracle. `mm` is mean absolute height error after the switch. `old`, `steps` and `sat` count selections from before the switch, updates and clipped thrust commands over 80 ticks. Frozen has no selections. Compute Table 2 by averaging the `mm` columns by case. Figure 2 reads the `old` columns directly.
- [blocks.csv](results/blocks.csv) has one row per fit. Subtract nearest loss from latest for `G` or from frozen for `B`. `D` subtracts sham `G` from shifted `G`. `dose` subtracts half `D` from full `D`. `H` is the change since sham in nearest minus capped loss. `R` is nearest minus oracle. Oracle and nearest coincide under sham.
- [tests.csv](results/tests.csv) gives estimates in mm, pointwise 95% Student intervals, extremes and sign counts for every contrast. Blank test fields mark descriptive contrasts. The four rows marked `primary=1` must all pass. Bonferroni adjustment covers all 15 tests. Signs concern a new block of 32 trials, not a single flight or the population mean.

## Design history and checks

Prior evidence came from base `fed5bce8b851a6264a90a64b0c7990a66ce540fa`. The first local commit of the [protocol](protocol.md), [runner](run.py) and [audit](audit.py) was `3afebcba67ad7936d56543860fd1791c7307b33c`, before scoring. This was not an external preregistration. There were no scoring deviations, skipped trials, pilot draws, replacements or changes to the locked programs. The first output is archived here. A second run in a fresh directory matched all four files byte for byte. The maximum scalar discrepancy was 1.14 × 10⁻¹³ mm. The audit rejected a separate copy with one loss increased by 1 mm.

Figure 1 reads the earlier [V50 tests](../../../study/volume_results/v50/tests.csv) alongside the new results. Table 1 reports the same prior study. The historical context uses [V41 scales](../../../study/volume_results/v41/effects.csv), [V46 refits](../../../study/volume_results/v46/tests.csv), [V49 depth histories](../../../study/volume_results/v49/effects.csv) and [recording omissions](../../../study/volume_results/depth_influence/omitted.csv). These are prior findings with their own decision rules. No prior observations enter the new tests. See the [original study guide](../README.md) for the historical reproduction commands.

After scoring, the integration pass bound local loop variables explicitly and standardized Python formatting. The original protocol commit retains the initial implementation. The checks compare regenerated evidence to the original tables.
