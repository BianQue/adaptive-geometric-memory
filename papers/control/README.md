# When computation and motion interact

[Revised manuscript](revision/paper.pdf) · [New experiments](revision/README.md) · [Review record](../../docs/revisions.md)

The guide below describes the archived study at `0e92284`.

[Main paper](../../study/control.pdf) and [supplement with the study map and timing stages](../../study/control_supplement.pdf)

A missed command makes the robot repeat its previous command. That changes its next view and the work needed to update the map. The paper tests three distinct outcomes: which positions remain reachable, when a complete reply arrives, and how much clear distance the issued action gives up.

## Reachable positions

The [V45 ring example](../../study/V45.md) shows why forcing the undisturbed delivery schedule can miss possible motions. With two repairs per tick, the forced set omitted reachable positions on 10 of 16 ticks. See the [tick counts](../../study/volume_results/v45/summary.csv), [witnesses](../../study/volume_results/v45/witness.csv), and [enumeration](../../study/v45.py).

The [V51 protocol](../../study/V51.md) instead keeps a set of possible cache tags per slot for each position and held command. In the [position table data](../../study/volume_results/v51/summary.csv), compare `extra_pos` for `blind` and `box`. On the grid, the count falls from 13,997 to 3,236. These counts sum distinct positions per tick. The boxes removed 77% to 91% of the excess across four cases.

Filter [layers.csv](../../study/volume_results/v51/layers.csv) to `method=box`. `missing_triple` is zero in all 76 layers, but combining tags admits impossible states. A position outside the bound is unreachable under the model. A position inside still needs a witness. See the [propagation code](../../study/v51.py) and [independent checker](../../study/v51_check.py).

## Figure 1 and Tables 1 through 3

| Main text | Reading the results | Protocol, data, and code |
| --- | --- | --- |
| Table 1. Scheduled edits | In 192 paired layouts, clustered versus spaced omissions produced 33 versus 16 contacts. Under full validation, edits produced 13 versus 31. The budget counts transforms, not elapsed time. | [V7 protocol](../../study/VOLUME.md), [results](../../study/volume_results/transition/summary.csv) for `drop` and `cache`, [simulation](../../study/volume_transition.py). |
| Table 2. Write policy | On 128 new layouts with full validation, keeping late work gave 7 clustered and 18 spaced contacts. Rolling it back reversed the ordering to 95 and 8. | [V11 protocol](../../study/VOLUME.md), [results](../../study/volume_results/commit/summary.csv) for `mode=cache` and `discard=0` or `1`, [simulation](../../study/volume_commit.py). |
| Table 3. First delivery | Four phases per recorded scan window give 300 schedules from 75 windows. Admitting four sectors per tick with partial writes gave a complete reply by index 7 in every schedule. `first=16` marks no reply within the window. | [V34 study notes](../../study/REVISION.md), [windows](../../study/volume_results/v34/windows.csv), [site summaries](../../study/volume_results/v34/summary.csv) for `forward` and `vary`, [sector replay](../../study/sector_test.py). |

## Does recovery preserve the fresh decision?

The [V42 replay](../../study/V42.md) reuses those windows. Compare the [admission widths](../../study/volume_results/v42/summary.csv) with the [individual commands](../../study/volume_results/decision_cost/commands.csv). In [regret.csv](../../study/volume_results/decision_cost/regret.csv), select `commit,4,sent`. Of 3,255 delivered decisions, 1,985 differed from the fresh choice. Of those, 420 tied and 1,565 lost clear distance. The `all` row includes fallback stops.

The [retrospective analysis](../../study/decision_cost.py) scores the best fresh clear prefix minus the issued prefix, capped at 3 m. It measures neither collisions nor travel. The [six-sector alternative](../../study/v42.py) matched all 4,800 decisions but supplied no complete map.

## Direct extraction on a running host

[V53](../../study/V53.md) compares local and tiled methods at three radii on five layouts, each run twice. In [summary.csv](../../study/volume_results/v53/summary.csv), `median` is the median of ten [trial medians](../../study/volume_results/v53/trials.csv) in milliseconds. Stage columns use microseconds. Local rebuilding was faster in every paired comparison. None of the [9,600 replies](../../study/volume_results/v53/ticks.csv) missed the 20 ms deadline. No rollback occurred, so the run cannot establish a delivery advantage for retention or certify other hardware.

## Reproduce the comparison

[Experiment commands](experiment.py) · [Manuscript source](../../study/control.typ)

Run these commands from the repository root. See [data access](../../docs/data.md) and [requirements and reproduction steps](../../docs/reproduction.md). `reproduce control` covers V42, V45, V51, [V53 verification](../../study/v53.py) using logged timestamps, and `decision_cost`. A new host trial measures new timings. Earlier simulations and scan collection have separate reproduction steps.

```sh
python research.py check control
python research.py fetch control
python research.py reproduce control
python research.py build control
```
