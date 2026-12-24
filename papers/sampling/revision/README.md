# Which observations should train a depth sampler?

[Read the revised PDF](paper.pdf). From the repository root, run `python research.py revision sampling` to regenerate all revised evidence and `python research.py manuscript sampling` to compare the rendered article. See the [setup and data requirements](../../../docs/revisions.md).

[Paper source](paper.typ) · [Protocol](protocol.md) · [Paired results](results/units.csv)

Random labels improved one-step decisions on every recording after averaging over shared histories. The advantage reversed on four of the six recordings and on average when each model controlled its own cache. The prespecified joint test on fresh simulated episodes failed. In the persistent regime the matched 95% interval extended to −.000837, short of the required −.001 margin. See Tables 2 and 3 for both comparisons.

## Reproduce the evidence

Run from the repository root. The run used CPython 3.12.12, NumPy 2.5.5 and SciPy 1.18.1. The build used Python Typst 0.15.2. The scripts use three CPU workers. Enable Python assertions. Exact ranking traces can depend on the numerical libraries and platform when scores nearly tie.

For a clean checkout, install the [sampling dependencies](../../../environments/sampling.txt) and follow the [data instructions](../../../docs/data.md). The replay verifies the six TUM archives, decodes the tiles in an isolated directory and checks each array against the [V52 manifest](../../../study/volume_results/v52/archives.json).

```sh
python research.py fetch sampling
python research.py revision sampling
```

For direct use of the scripts below, the decoded arrays must already be at `data/v52/{xyz,rpy,360,desk2,floor,room}.npy`.

Pass a **new** output directory to the runner. It refuses to overwrite existing evidence. The auditor can also check the included directory directly.

```sh
python papers/sampling/revision/run.py rerun/sampling-new/replay
python papers/sampling/revision/audit.py rerun/sampling-new/replay
python papers/sampling/revision/audit.py papers/sampling/revision/results
python -c "import typst; typst.compile('papers/sampling/revision/paper.typ',root='.',output='rerun/sampling-new/paper.pdf')"
```

The protocol and runner were locked locally at `eb75198a077a0164816305a1ab70dd6036e20112` before scoring, against base `fed5bce8b851a6264a90a64b0c7990a66ce540fa`. This is not an external registration. The new data are controlled stochastic episodes. The camera replays use previously studied recordings. The earlier [V43](../../../study/volume_results/v43/summary.csv) and [V52](../../../study/volume_results/v52/overall.csv) estimates come from those experiments' archived results.

## Read the results

Each row pairs all policies on one recording and action stream or one simulated episode. There are 24 recording runs and 120 generated episodes. `seed` is the world seed, zero for fixed movies. `action` is the paired permutation seed. `steps` excludes the fully observed initial frame. All losses average the post-write frame loss across decisions. Lower is better. Use equal movie weights after averaging the four streams. Treat whole simulated episodes as independent units within each regime.

| Fields | Interpretation |
| --- | --- |
| `match_r`, `match_s`, `changed` | R and S on A's state and number of proposed tiles unique to R per decision. |
| `random`, `selected`, `all`, `greedy`, `cycle` | Autonomous R, S, A, greedy and cyclic loss. `random` refers to the training rows. Every mixed action contains 12 random and 12 ranked reads. |
| `*_old` | Share of post-write tile decisions aged at least 32. |
| `withheld`, `pure` | Output writing only the ranked half, and unrestricted top 24 on A's pre-write state. Subtract each from `all` for Table 4. |
| `bias_r`, `bias_s` | Mean random or selected label minus the full pre-write mean on A's trajectory. |
| `top_gap`, `estimate` | Pure R minus S proposal gap and the estimate using only the random sample. The separate mixed estimator in Table 5 is post hoc and printed by the auditor. |
| `trace` | SHA-256 of ordered single-byte indices at each step for A, R, S, greedy, cycle, matched R and S, then pure R, S and A. |

The audit imports no runner functions. It regenerates worlds, reconstructs each cache using last-read indices, maps missing depths to a sentinel, and uses a padded grid for neighbours. It requires the complete seed roster, exact decision digests and metric agreement within `1e-12`. It prints the paired contrasts, wins, leave-one-recording-out ranges and episode intervals. A deliberate change to `match_r` in the last null episode was rejected. The independent replay shares the same numerical solve and random number library, so it cannot detect every common modeling error.

After scoring, the integration pass bound local loop variables explicitly and standardized Python formatting. The original protocol commit retains the initial implementation. The checks compare regenerated evidence to the original tables.
