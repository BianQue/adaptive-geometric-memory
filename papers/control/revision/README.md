# Reachability with retained repairs and bounded disturbance memory

[Read the revised PDF](paper.pdf). From the repository root, run `python research.py revision control` to regenerate all revised evidence and `python research.py manuscript control` to compare the rendered article. See the [setup and data requirements](../../../docs/revisions.md).

[Manuscript](paper.typ) | [Local protocol](protocol.md) | [Decisions](decisions.tsv) | [Results](results/summary.csv)

Depth two contained all exact states on 208 post-action layers. It met both prespecified targets in **three of six** new primary cases. The cold periodic ring had no extra position to remove. On both new grids, distinguishing two recent disturbance choices cut false alarms but processed more source records than exact propagation. No method is uniformly preferable on these measures.

## Reproduce from the repository root

Use Python 3.12 with assertions enabled. The experiments need only the standard library. The manuscript build below uses the Python `typst` package (tested with 0.15.2). Choose a fresh output directory. The solver refuses any existing directory. The independent audit reads the named directory without changing it.

```sh
python -B papers/control/revision/run.py rerun/control-new/replay
python -B papers/control/revision/audit.py rerun/control-new/replay
python -B papers/control/revision/audit.py papers/control/revision/results
python -B papers/control/revision/falsify.py
python -c "import typst; typst.compile('papers/control/revision/paper.typ', root='.', output='rerun/control-new/control.pdf')"
```

[run.py](run.py) imports the legacy observation and product transfer from [V51](../../../study/v51.py). It merges full states to enumerate reachable sets and saves one witness path per triple. The abstraction uses only the model and its own previous records. The solver checks the actual tags of every exact triple against the products for its saved path. It also tests inclusion of each product in its parent and of each projected key in the blind bound.

[audit.py](audit.py) imports neither solver. It propagates exact states with every reachable suffix as well as without labels. It checks membership for **all** those suffixes. Its transfer uses a capped dirty-count dynamic program. It counts overlapping boxes by recursive disjoint decomposition and checks all supplied rows, including fingerprints and examples. The 304 legacy rows must match [the V51 archive](../../../study/volume_results/v51/layers.csv). To repeat a corruption check, copy the results directory, change the last field of the first data row in any CSV to `wrong`, and run the audit on the copy. Each of the three individual corruptions was rejected. This checks evidence content, not file provenance or code integrity.

[falsify.py](falsify.py) checks the worked examples Rw and Bw, enumerates the strict separation construction through depth eight and checks 203,672 small transfer inputs against concrete enumeration. These are post-lock diagnostics. They were not used to change any target, case or algorithm.

## Read the evidence

- [layers.csv](results/layers.csv) has 1,248 case, tick and method rows. `nominal` is the zero-path delivery bit. `mixed` means both service outcomes occur in exact propagation. `sources` and `records` count input and output records for that update. Counts of positions, pairs and triples ignore labels. `missing` and `extra` compare sets with exact at the same tick.
- [summary.csv](results/summary.csv) sums per-layer counts except `peak`, the maximum output record count. `mixed` counts layers and repeats across methods. Compare `2 * last2.extra_pos <= box.extra_pos` only if the latter is positive. Compare `last2.sources < exact.sources` separately. Rw, Bc and Bw meet both. Rc meets only the record target. Gc and Gw meet only the precision target. Old cases and S are separate.
- [examples.csv](results/examples.csv) records the earliest discrepancies by case, method and type. `extra` is a position. `phantom` is an impossible triple. `missing` is a reachable triple at a position absent from the forced replay, with one admissible disturbance word through that tick. Bytes are hexadecimal. Position is x then y. Command and disturbance codes are 0 stop, 1 east, 2 south, 3 west, 4 north. Triple bytes append the command and one tag per slot, with 1 for zero, 2 for one and 4 for empty. Layer fingerprints use SHA-256 of lexicographically sorted concatenated records. A labelled record inserts the suffix oldest first after the command and uses bit unions for the tags. Blind records end at the command.

The solver and protocol were committed locally at `564975617c47b1018b69e05d5983ccae25f95080` before scoring. There were no changes to the locked cases, targets or solver after scoring. The old results were visible. This is neither external preregistration nor external replication. Propagation counts exclude verification, reference runs, witness bookkeeping and union scoring. They do not measure time or memory in bytes.

## Retrospective context

The manuscript reads its new tables and grid chart from the committed summary. Historical comparisons are descriptive and use the original archives. The [V7](../../../study/volume_results/transition/summary.csv) and [V11](../../../study/volume_results/commit/summary.csv) rows give contacts and realized misses by assignment. See [V42](../../../study/volume_results/v42/summary.csv) for `all,vary,commit,4` and [decision cost](../../../study/volume_results/decision_cost/regret.csv) for `commit,4,sent`. In [V53](../../../study/volume_results/v53/ticks.csv), sum `builds` by radius on `mode=commit` and `tick>0`. Each radius has 790 such rows of 16 tiles. Across all rows, `rollback` sums to zero. These comparisons do not validate the finite model for physical motion.

After scoring, the integration pass bound local loop variables explicitly and standardized Python formatting. The original protocol commit retains the initial implementation. The checks compare regenerated evidence to the original tables.

The [protocol](protocol.md) records a post-scoring correction of lost superscripts. Refer to the executable at `5649756` for the original grid expressions.
