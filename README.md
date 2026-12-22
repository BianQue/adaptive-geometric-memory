# Geometric computation and feedback

[Inference](inference.pdf) · [Supplement](inference_supplement.pdf) · [Control](control.pdf) · [Supplement](control_supplement.pdf) · [Sampling](sampling.pdf) · [Reproduce the focused studies](FOCUS.md)

三篇稿件聚焦三个问题：变化后继续学习有多少收益，运动改变计算负载时哪些位置仍然可能到达，以及等观测预算的探索能否缓解信息饥饿。所有材料均为研究稿，尚无外部人类复现或实机执行器实验。

- **Inference.** Across 20 independent fits the advantage of retrieving similar examples over using the latest label declined under both full shifts. A reliable sign reversal was not established. The scale comparison, practical threshold sensitivity and failed depth transfer remain in the main article.
- **Control.** Joint tag propagation contained every reachable state in four finite cases. On the laser replay 420 of 1,985 changed directions tied for best. After removing both full-field copies, the local crop was faster than demand-only tiles on every paired trial. No replies were late under the 20 ms deadline.
- **Sampling.** Choosing 16 tiles greedily and eight at random reduced loss on three of six recordings against greedy and two against cycling. The joint test failed. Each policy acquired 24 of 192 tiles and updated its own cache.

[Earlier evaluation](ATTRIBUTION.md) · [V34–40](REVISION.md) · [Sensor studies](SPLIT.md) · [Decision log](decisions.tsv)

## Archive through V26

[Research draft](manuscript.pdf) · [Typst](manuscript.typ) · [Design and follow-ups](VOLUME.md) · [Results](volume_results/) · [Reviews](REVIEW.md) · [Decision log](decisions.tsv)

三维净空查询可以保持完全一致，同时因更新成本改变仿真轨迹。在 192 个新布局中，直接丢弃命令时，集中和分散触发分别有 33 和 16 个布局发生接触。把相同时序施加到远处观测，在每步刷新超过四个切片就沿用旧指令、但仍写入全部更新的模型中，普通缓存分别为 13 和 31 个。按查询范围验证时，两组都是 14 个。这个结果依赖模拟的更新上限。真实深度回放未通过稳定加速门槛，不能据此推断机器人安全收益。

V8–V14 update: the 100 µs timing prediction failed. In the work-count model, rolling back writes reversed the schedule ordering. Partial updates bounded recovery but hurt under spaced edits. In 128 new simulated layouts (V13), two versions versus one with the same front-first service reduced contacts from 46 to 26 under clustered edits and 15 to 5 under spaced edits. Capacity doubled. This result concerns scheduled edits and counted transforms, not physical deadlines. See [V13 counts](volume_results/versions/summary.csv), [paired contrasts](volume_results/versions/tests.csv) and [V8 clock](volume_results/latency/tests.csv).

V14 removed injected edits. The primary 33 × 33 first-return camera comparison failed: two versions yielded 55 contacts versus 54 for one on 64 layouts. The secondary 17 × 17 arm yielded 39 versus 48. [Camera results](volume_results/camera/summary.csv) · [Paired intervals](volume_results/camera/tests.csv) · [Post hoc fixed-pose replay](volume_results/camera/matched_totals.csv).

V15 identified a counting confound. All 1,890 older-version hits in the lower-resolution V14 fixed-pose replay were empty. Sharing the constant empty field on 64 fresh layouts removed the low-resolution contact difference (23 vs 23). The primary higher-resolution comparison also failed (39 vs 42; paired upper bound zero). [V15 results](volume_results/empty/summary.csv) · [Hit classification](volume_results/empty/v14_hits.csv) · [Service premise](volume_results/conditions/bounds.csv).

V16 changed the plant, map and planner. On a gantry with moving shelves, all three capped policies placed the load in 1/64 layouts at four transforms; the unrestricted and direct footprint controls each completed 8/64. In V17, knowing the shelves’ travel limits gave 64/64 versus 5/64 with a full snapshot, a feasibility control with privileged prior geometry. [Gantry records](volume_results/gantry/summary.csv) · [Reverse search](volume_results/gantry/reverse_totals.csv) · [Travel control](volume_results/sweep/summary.csv).

V18–19 change the planning mask. Retaining occupied cells improved placements from 9 to 114 of 128 on ordinary shelves; an overhead route with prior information achieved 128. The full union placed 0/64 after a temporary door reopened. Backoff placed 49, versus 48 with 16 frames. The paired advantage over fixed 16 across both conditions includes zero. [History](volume_results/history/summary.csv) · [Reopening](volume_results/reopen/tests.csv) · [Exact sign sensitivity](volume_results/reopen/sensitivity.csv).

V20–22: rescue and fixed 16 tied at 78/192. With delayed cuts, backoff and fixed 16 tied at 21/128, with 83 vs 39 contacts. A periodic forecast supplied with the mechanical family achieved 102/128. On new layouts the same predictor fell from 38/48 to 8/48 after speed changes. These are simulated closed-loop outcomes; the transfer test failed. [V20](volume_results/evidence/tests.csv) · [V21](volume_results/delayed/tests.csv) · [V22](volume_results/shift/tests.csv).

V23 changed information within fixed physical schedules. Correct notice at tick 19 raised placements from 8 to 26 of 48, while an incorrect notice in the constant-rate control reduced them from 33 to 18. The externally supplied rates are privileged. [Paired tests](volume_results/intervention/tests.csv) · [Outcomes](volume_results/intervention/summary.csv).

V24–25: a two-clock selector increased placements from 10 to 28 of 48 when the true change was in its library. On held-out rates and change times it placed 13 vs 15 and 17 vs 17 under reversed rates. The transfer gate failed. [Known clocks](volume_results/selection/summary.csv) · [Unseen schedules](volume_results/unseen/summary.csv) · [Paired tests](volume_results/unseen/tests.csv).

[Post hoc first action comparison](volume_results/divergence/summary.csv) counts selector vs ordinary differences once per layout and regime. `first = -1` means identical actions throughout.

V26 reuses the V25 worlds. [Pairwise upper bounds](volume_results/pair/summary.csv) require a single policy that succeeds under both candidate trajectories, given their complete hypothetical futures. This is a post hoc feasibility calculation. Regenerate with `python volume_pair.py rerun/pair` and compare both CSV files to `volume_results/pair/`.

![Matched command and observation interventions](volume_results/delivery.svg)

### Reproduce the 3D experiments

Tested on one Windows host with Python 3.12 and optimized Rust. Run in the repository root, with Python assertions enabled. On Unix use `.venv/bin/python` and `rerun/field.so`. The compiled library is local and excluded from Git. Build the current kernel for verification. For historical timings use the corresponding design commit and note that absolute times and resulting deadline events depend on host and load.

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r volume-requirements.txt
New-Item -ItemType Directory -Force rerun
rustc --edition 2021 --crate-type cdylib -O volume.rs -o rerun/field.dll
.venv/Scripts/python.exe volume_report.py
.venv/Scripts/python.exe volume_transition.py rerun/new-transition
.venv/Scripts/python.exe volume_report.py --full
.venv/Scripts/python.exe typeset.py
```

The short audit verifies archived digests and regenerates key tables including the transition test. `--full` additionally checks the V1 stored traces against a dense distance transform, replays V2 with the original delivery events and regenerates V4, V6, V7, V11, V12, V13, V14, V15, V16, V17, V18, V19, V20, V21, V22, V23, V24 and V25 and replays V8 delivery masks. These are deterministic checks on a fixed software stack, not independent timing trials. `--figures` regenerates the figure and descriptive tables in place. Use a new output directory per new run. The timing experiments below are separate from the archive check.

```powershell
.venv/Scripts/python.exe volume_run.py rerun/new-v1
.venv/Scripts/python.exe volume_verify.py rerun/new-v1 rerun/check-v1
.venv/Scripts/python.exe volume_dynamics.py rerun/new-v2
.venv/Scripts/python.exe volume_dynamics_verify.py rerun/new-v2 rerun/check-v2
.venv/Scripts/python.exe volume_roi.py rerun/new-v5
```

### Follow-up experiments

```powershell
.venv/Scripts/python.exe volume_report.py --followup
.venv/Scripts/python.exe volume_report.py --followup --full
.venv/Scripts/python.exe volume_clock.py rerun/new-clock
.venv/Scripts/python.exe volume_clock_check.py rerun/new-clock rerun/new-clock-analysis --replay
.venv/Scripts/python.exe volume_commit.py rerun/new-commit
.venv/Scripts/python.exe volume_partial.py rerun/new-partial
.venv/Scripts/python.exe volume_versions.py rerun/new-versions
.venv/Scripts/python.exe volume_camera.py rerun/new-camera
.venv/Scripts/python.exe volume_empty.py rerun/new-empty
.venv/Scripts/python.exe volume_gantry.py rerun/new-gantry
.venv/Scripts/python.exe volume_gantry_verify.py rerun/new-gantry rerun/gantry-check
.venv/Scripts/python.exe volume_sweep.py rerun/new-sweep
```

The follow-up audit checks stored V8–V25 tables and reconstructs plane states, write masks and version occupancy. Adding `--full` replays V8 and regenerates V11–V25 in isolation. These commands need the current Rust library. For raw V9–V10 timing runs first obtain the 32 collections via `workload_data.py` as described below. Run `volume_repair.py rerun/new-repair` and `volume_fan.py rerun/new-fan`. Fan checks the supplied depth manifest and invariant full counts against the archived V9 data. The 512 pairs revisit archive inputs; neither timing experiment uses actual robot actions. V9 times geometry plus choice; V10 times geometry alone. The camera projection covers only a subset of the window. The fixed full fan cannot skip any projected changes.

| Protocol lock | Input and output |
| --- | --- |
| V8 `eef5e51` | `clock/` recorded ticks and host; `latency/` derived statistics and reconstructed V7 effective changes |
| V9 `91bfbf9` | `repair/` compiled band repair, same old data and synthetic controls |
| V10 and V11 `ebba631` | `fan/` restricted directions; `commit/` rollback and frontier reconstruction |
| V12 `4d038fd` | `partial/` maximum four actual plane transforms after initialization |
| V13 `060cff1` | `versions/` one/two distinct occupancy versions per active position |
| V14 `05b8ece` | `camera/` simulated first-return feedback; `matched*.csv` fixes poses to the unrestricted 33 × 33 trajectory after observing the primary result |
| V15 `7073b9d` | `empty/` shared empty field and charge ablation; `conditions/` post-review checks of V13–15 |
| V16 `f11273c` | `gantry/` Cartesian transfer; nonempty plane budgets and reverse search verification |
| V17 `6583d29` | `sweep/` local, global and known travel limits with direct obstacle expansion |
| V18 `f57b583` | `history/` local occupancy unions and prior route |
| V19 `8618d45` | `reopen/` matched temporary obstruction; window counts and sign sensitivity added after scoring |
| V20 `e847de4` | `evidence/` height, reopening and negative evidence |
| V21 `304627d` | `delayed/` delayed sections, review shortcut and matched forecasts |
| V22 `cf56ba1` | `shift/` forecast under phase speed and random clock changes |
| V23 `0006bce` | `intervention/` within-world forecasts with correct or false notifications |
| V24 `1fd4019` | `selection/` automatic choice from two specified clocks |
| V25 `f1ebd3a` | `unseen/` shift time, magnitudes and shelf direction |

For V20–22 and `--full` also build the search library. From a fresh checkout use new output paths (on Unix replace `.dll` with `.so`). Run with assertions enabled.

```sh
rustc --edition 2021 --crate-type cdylib -O occupancy.rs -o rerun/occupancy.dll
python volume_evidence.py rerun/evidence
python volume_delayed.py rerun/delayed
python volume_shift.py rerun/shift
python volume_intervention.py rerun/intervention
python volume_select.py rerun/selection
python volume_unseen.py rerun/unseen
python volume_divergence.py
python volume_plot.py
```

The V20 reproduction compares decompressed records and CSV contents except `ns` and host identity. Raw timings are a single descriptive pass. V21 also requires the archived V19 trace to check the reviewer shortcut. V21–22 replay a shared forecast model; independent first-action propagation checks the planning computation.

Reproduce V18 and V19 separately with `python volume_history.py rerun/history` and `python volume_reopen.py rerun/reopen`. Use new destinations. Compare decompressed traces and the CSVs. Use the corrected verifier on current main; see REVIEW.md.

For V12–15, `px,py,pz` and `digest` on missed ticks are unrestricted shadow values computed afterwards. `ax,ay,az` are issued commands. `mask` encodes selected writes relative to the current window. `peak` and `capacity` count persistent occupancy and transformed bytes, excluding metadata and temporaries. V12–14 charge refresh slots; in V14 a cached empty plane costs a slot despite taking a constant shortcut. V15 `units` counts refreshes; `transforms` counts nonempty transforms for bounded methods, and all 23 native transforms for unrestricted rebuild. Counts exclude the cold start; delivered includes it. Later audit scripts do not change earlier timing records.

V3 requires the separately supplied TUM RGB-D desk, plant and cabinet recordings. Use `tum.py` after creating `data/`, then `volume_depth.py rerun/new-v3`. See `expanded/desk.sha256` and `expanded/transfer.sha256`. Only frame hashes and derived measurements are distributed. This is camera-relative endpoint projection with nominal intrinsics, not calibrated navigation or robot intervention.

- V1 `2b49112` and V2 `68361a7` measured wall time against synthetic cutoffs. Late computations still commit. `volume_results/passes.csv` gives V2 variation across five passes. The USB camera and onboard computing budgets of a real platform were never measured. Raw per-tick decision times are ns, summarized time differences are ms. The pilot runner uses 0 and 1; the earlier development exploration also used 2 and 3 and was not archived in full.
- V3 `3f26301` tests depth transfer. V4 `863743b` fixes delivery or schedules six misses. V5 `fd8ad72` tests deferred validation, including insertion and deletion outside the current envelope. V6 `678f986` and V7 `403b964` impose a count threshold. The simulation does not abort work or charge actual latency in these arms. Each commit names a local design lock, not a public preregistration.
- `transition/trace.csv.gz` records the trigger tag, builds, delivery and outcomes per cycle. The direct command arm uses the tag only as a schedule label. `transition/tests.csv` uses paired layouts. `interaction.csv` is a post hoc difference of two within-layout differences. The exposure changes when a run ends early. `same` in the bridge table counts identical trajectory digests, not just equal outcomes.
- The 2D paper and earlier depth studies are preserved below. This is an unsubmitted research draft. No external laboratory, physical robot or production scheduler has validated this result.

## Earlier study: When should a planner forget collision geometry?

[English paper](planner-study.pdf) · [Typst source](planner-study.typ) · [Protocols](PLANNER.md) · [Measurements](planner_results/) · [Gap analysis](planner_analysis/) · [Reproduction](planner_verification.json) · [Review responses](REVIEW.md)

在机器人激光记录上运行 A* 和 Dijkstra，比较何时构建、更新及丢弃碰撞几何。三个评估序列上，保留缓存少建 53%–72% 的碰撞掩码，但 A* 的耗时比几何平均为 1.256。外部 SENA 序列的按需验证少建 85.2%，计时只下降 2.8%，未达到 10% 的门槛。查询来自实际运行的规划器；地图与任务来自离线处理，未执行路径。跨帧复用的损失界和中断对照见论文第 4、5、8 页。本研究没有证明通用机器人加速或安全收益。

![Construction counts and measured time](planner_analysis/builds.svg)

### Reproduce the planning experiments

Run from the project root, 64-bit CPython 3.12, Rust with Cargo, assertions enabled. The Python requirements below are the tested subset for this study. On Unix replace `.venv/Scripts/python.exe` with `.venv/bin/python`.

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r planner-requirements.txt
cargo build --release --locked --manifest-path planner/Cargo.toml
cargo test --release --locked --manifest-path planner/Cargo.toml
.venv/Scripts/python.exe -u planner_verify.py
.venv/Scripts/python.exe -u planner_recheck.py
.venv/Scripts/python.exe -c "import typst; typst.compile('planner-study.typ',output='planner-study.pdf')"
```

The first verifier downloads three inputs if missing, checks their SHA-256 digests and reconstructs grids, solver calls and policies. Data and per-call traces remain under ignored `data/planner/`. It uses one new timing pass; it matches deterministic fields to every original repetition, checks unique pass keys and rebuilds archived timing summaries from raw passes. The second verifier requires the first one's generated maps and traces. It recomputes the matched reversal, skipped epochs, gap statistics and SVGs into a new directory. CSV byte and figure comparisons target the recorded Windows software stack; different text serialization, font stacks or numerical libraries may affect bytes. No claim that elapsed times are reproducible bit for bit. `release.py --verify-planner` checks the packaged study using a cached Cargo toolchain and local input links if present. The source archive excludes recordings and compiled artifacts.

For new timings after the verification run, execute `planner_run.py`, `planner_follow.py`, `planner_runtime.py` and `planner_external.py` in order. These write under `rerun/planner/`, never replace archived measurements. `planner_price.py` regenerates the offline price experiment, and `planner_skip.py` runs the interruption contrast. `planner_report.py` is a maintainer command that writes `planner_analysis/` using locally regenerated traces and the original timing tables.

### Evidence and provenance

- [IR-MCL data instructions](https://github.com/PRBonn/ir-mcl/blob/aab8c91b37e59f94442d8eddfa2f920ab1ecc4c5/PREPARE_DATA.md) and [sensor model](https://github.com/PRBonn/ir-mcl/blob/aab8c91b37e59f94442d8eddfa2f920ab1ecc4c5/mcl/sensor_model.py). Kuang et al., RA-L 2023. `planner_data.py` pins the converted SLAM and IPBLab archives. Use of a supplied pose does not ensure online localization.
- [MRPT SENA data and sources](https://github.com/MRPT/mrpt/tree/45f302f26b1717170e56de7b866d5e4e1fb95440/modules/mrpt_data/datasets). `planner_external.py` decodes only the pinned file, using the serialized scan, sensor transform and intervening robot motion. Neither access nor a software licence grants blanket redistribution rights in recordings. Consult original providers before reuse. No raw scans, poses or maps are distributed here.
- `planner_results/runs.csv` contains the nine P1 passes, `follow/` the P2 controls, `price/` the model, `runtime/` the causal P4 gate and `external/` P5. `ns` includes update, allocation, search and destruction; it excludes scan conversion and change-list production. `stale` and `false_clear` are repeated shadow counts, never exact-policy errors. `cost` in search runs is summed path length for solved tasks, whereas `price/` and `schedules.csv` use normalized builds. P5 `schedules.csv` covers global decisions only; `actions.csv` includes the three stamp arms.
- `planner_analysis/coupling.csv` is a post hoc analysis of 230 overlapping window instances, two searches and seven prices. `bound` counts missed nonadjacent rewards, `local` sees the current request set, and `full_history_regret` uses P3 telemetry. `skip.csv` holds modeled total costs; `skip_summary.csv` holds excess over each trace optimum, suffix 0 for intact and 1 for skipped. A skip is an experimental edit of the request stream, not a measured robot fault.
- Local design locks: `e8f8e0a` (P1), `f9c40d6` (P3), `87d1a36` (P4), `8a05ab9` (P5), `b32adb5` (P6). The audit trail records local decisions rather than a third-party preregistration. Results do not warrant a general deployment recommendation. The two earlier studies follow below.

## Earlier study: What a depth index must remember

[English manuscript](query-study.pdf) · [Source](query-study.typ) · [Workload lock](WORKLOAD.md) · [Precision lock](PRECISION.md) · [Results](workload_results/) · [Verification](workload_verification.json) · [Review](REVIEW.md)

查询分布能改变一个深度索引需要保留的信息。固定遍历顺序下，省掉一次读取等价于在对应区间内放置一条分箱边界。区间嵌套使读取预算超限率也能直接优化。已知八个阈值时，每个 8×8 单元只需 513 种状态即可复现指定局部判定。这个下界要求查询足以区分单元内的位置，不能外推到任意决策系统。

两项主实验均未达到预设的 10% 降幅。第一批波恩数据少读 4.44%，第二批按任务族等权少读 4.20%。记录的深度是真实观测，查询是离线构造的。端到端计时没有支持部署加速。请把本稿视为计算研究，不能据此推断传感器节能、机器人安全或全场景三维重构能力。

### Reproduce the query study

Run from the project root with Python 3.12. On Unix use `.venv/bin/python`. Do not enable Python optimization: checking relies on assertions.

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe workload_data.py
.venv/Scripts/python.exe workload_verify.py --jobs 4
.venv/Scripts/python.exe workload_checks.py --timing
.venv/Scripts/python.exe -c "import typst; typst.compile('query-study.typ', output='query-study.pdf')"
```

The downloader needs HTTP range support. It reads selected depth members of 24 [Bonn](https://www.ipb.uni-bonn.de/data/rgbd-dynamic-dataset/) archives and eight [Washington RGB-D Scenes](https://rgbd-dataset.cs.washington.edu/dataset/rgbd-scenes/) archives (v1). The latter include media and MATLAB boxes; analysis reads only depths and boxes. Follow provider conditions and cite Palazzolo et al. and Lai et al. The repository grants no rights to their data. Raw archives, depth files and annotations stay under ignored `data/workload`. Derived frame manifests include raw PNG and decoded raster SHA-256; `annotations.csv` includes a digest of each annotation file. We did not establish a blanket redistribution licence. Confirm access with the providers if unavailable.

`workload_verify.py` writes a fresh folder under `rerun/` and checks 14 deterministic outputs including the SVG. The reference uses the versions in the manifest on Windows. Other font stacks can change SVG serialization. Timing is rerun separately. `audit.csv` stores model × pair × law aggregates, not individual trials. `wrong` means fitted to uniform thresholds. `coarse` uses 6 depth bits and 4 location bits, with a larger table than 4/6. In `precision.csv` read `bits` as **location** bits and `selected` as the validation choice. `uw_*` are separate replications, not additions to the first lock. The annotation result and unrestricted optimum are post hoc diagnostics. This experiment uses a dense backing raster throughout.

## Previous study: When a spatial witness saves a depth read

[论文 PDF](archive-study.pdf) · [论文源文件](archive-study.typ) · [实验结果](expanded/) · [复现步骤](#reproduce) · [审稿与回复](REVIEW.md) · [实物实验方案](PHYSICAL_PROTOCOL.md)

This repository accompanies a computational study of adaptive geometric memory. It includes the manuscript, depth-query and MuJoCo experiments, per-query results, and scripts for reproducing the figures. The paper is a research draft and has not been submitted.

**状态：可复现的计算研究稿，未投稿。** 这项实验研究的是固定容量的几何记忆，和一台模拟设备如何在粗扫与局部精扫之间分配有限采样。新一轮分析使用其他团队采集的真实机器人记录，没有自主执行任何新实物干预。

[首轮计划](PROTOCOL.md)之后，依次追加了[编码修订](FOLLOWUP.md)、[连续任务](BOARD.md)、[审稿补充实验](REVIEW_PLAN.md)和[策略选择](POLICY.md)。这些计划没有公开注册。[决策日志](decisions.tsv)记录哪些设计受前一轮数据影响。[文献记录](source_records.json)保存检索到的原始书目信息，部分是查重时读过但未在正文引用的预印本。

## 真实机器人归档扩展

[七项假设与最低证据](ROBOT_PROTOCOL.md) · [数据源、许可与筛选](ROBOT_DATA.md) · [正式和探索性结果](robot_results/) · [复算清单](robot_core_verification.json)

新稿的主张是给定归档深度、固定圆盘和探测距离分布时，能计算每块数据何时被读取。UR10e 的 96 张真实抓取前深度图上，六种等字节编码都与直接逐像素判定一致。相对 `point10`，`zeros` 在近表面少读 236 块，在独立距离多读 48 块。把偏移下限从 0.5% 改为 2% 或更换量化器均会反转原优势。CRIA 的 150 次试验揭示力峰与任务结局的关系受采集条件和时序影响。合成查询不是已执行动作。因果边界和负结果见英文稿。

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements-robot.txt
.venv/Scripts/python -u robot_reproduce.py --fetch
```

完整验证另加 `--with-hsr`，例如 `.venv/Scripts/python -u robot_reproduce.py --fetch --with-hsr`，首次约需额外 8.14 GB 下载。已下载时省去 `--fetch`。`hsr_*` 保存 48/6/67 次训练、验证、测试记录及测试结果。HSR 的近表面读取差为 −159 块，独立距离为 +7 块，后者的不确定区间包含零。此前在 UR10e 占优的近距量化编码未在 HSR 上超过 `zeros`。官方训练 `trial_041` 与测试 `trial_103` 的 589 帧及记录重复。没有用 HSR 训练模型。原分组与排除 `103` 后的敏感性分析并列保留，详见 [重复记录](robot_results/hsr_overlap.csv) 和 [去重结果](robot_results/hsr_unique_summary.csv)。完整重跑见 [校验记录](robot_verification.json)。

The core command downloads the 150 CRIA episodes, selected UR10e zip members and the GraspNet example for noncommercial research. See provider restrictions in `ROBOT_DATA.md`. It verifies 728 input hashes and runs the six fixed codecs, zero-budget test, trial scores, mask probes, threshold integration, exhaustive fixtures, offset and method contrasts, and the exploratory transfer rule using `expanded/summary.csv`. It writes to a fresh folder and compares 25 files with `robot_results`. Omit `--fetch` to use a local cache. The local lock is commit `2eecbd0`. No test set was publicly preregistered. The robot extension requires the separate lock above; the original pipeline below still uses the original lock.

`ur_tiles.csv` contains per-trial strata. `ur_summary.csv` and `mask_summary.csv` use the `ref` column for contrasts. Read `far` as independent reach, not necessarily more distant. `offset.csv` uses −1 for that control; intervals are reads per query, `delta` is the total. `choice.csv` reports average regret against the better code at each of 101 shares, not observed device cost. `ur_auc.csv` distinguishes all and executed runs; `cria_strata.csv` includes the deliberately leaky negative-ID diagnostic. Trial bootstrap intervals for CRIA are conditional diagnostics, not population inference.

## 先看结果

`dashboard.html` 可以直接打开，拖动接触扣分查看三种策略的排序如何变化。`expanded/margin.csv` 是最终复核时新增的同物理余量实验，固定原策略的选择，仅把均匀扫描的判定余量改到 1 mm。`verification.json` 是归档程序独立解压、使用同一批输入和软件环境复跑的文件校验记录。

1. `expanded/summary.csv`、`contrasts.csv`：按 22 个 Middlebury 场景组、7 个 ETH3D 场景组等权平均。`near` 是主分析，`far` 是距离与场景中心深度独立的对照。原假设 H1 通过，H2 失败。`min4` 是精确深度基准，`adaptive` 是最初算法，`zeros` 为看过首次结果后开发的版本。统计量是每个动作的逻辑请求数，不是物理读盘次数或耗时。
2. `expanded/raw`：逐动作原始输出。`clear=1` 表示观测网格上可通过。`min=0` 表示覆盖区有缺失。`roi` 和 `global` 是几何计数，不是额外两套决策系统。`strata.csv` 按动作统计，区分放行、可观察的障碍、缺测。`p0` 到 `p4` 是不同读取预算下能作出判定的比例。
3. `expanded/temporal.csv`、`motion.csv`、`transfer.csv`：真实深度序列，合成查询。相机运动、场景变化和投影空洞都会改变错判率。不能当成真机碰撞记录。
4. `expanded/contact.csv`、`board.csv`、`stress.csv`、`sweep.csv`：MuJoCo 模拟。`pick=-1` 为不执行，`hit=1` 为模拟接触。只有选中的动作才实际进入引擎。`possible` 来自独立的解析几何测试，不输入决策。`thin=1` 对应 0.9 mm 窄障碍。`sliver` 对应 0.2 mm。`samples` 在单次实验是本次新增采样，在连续任务是同一桌面上累计新增采样。常驻载荷 `payload` 不含键、内存分配及临时缓冲。
5. `expanded/route.csv`、`routing_contrasts.csv`：在 64 个旧布局上拟合一个阈值，在 128 个新布局上比较三种名义条件和一个失配条件。一个批次的八个目标提前可见。这里的策略是明确的单阈值学习器，不能假设它能预测未知的下一项任务。对安全要求严格的应用不应按本稿的示例损失函数做决定。

## Reproduce

Tested with 64-bit CPython 3.12 on Windows. Use an isolated environment. The lock file records the tested releases, including binary dependencies. The working directory is the extracted project root. No GPU, cloud credentials or training required. Allow several GB for the environment, downloads and temporary results. Check data-provider terms before redistribution. No source dataset is bundled.

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python -u reproduce.py --fetch
.venv/Scripts/python -c "import typst; typst.compile('archive-study.typ', output='archive-study.pdf')"
```

On POSIX replace `.venv/Scripts/python` with `.venv/bin/python`. Package availability, matplotlib SVG and floating-point equality on other platforms are not verified. Omit `--fetch` if the raw files already exist. `reproduce.py` checks 51 SHA-256 input records, extracts ETH3D, verifies the codec and counterexamples, regenerates all experiments under `rerun/clean`, compares 67 outputs to `expanded` and writes `verification.json`. It compares decompressed CSV bytes and SVGs, not gzip timestamps or PDF metadata. For a quick test without network access run `.venv/Scripts/python checks.py`. Running `statistics_report.py` and `figures.py` reads the bundled results; that alone does not replicate acquisition or decisions.

The tested pipeline uses `acquire.py` for [Middlebury 2014](https://vision.middlebury.edu/stereo/data/scenes2014/) and [ETH3D](https://www.eth3d.net/datasets), `tum.py` for [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download), `experiment.py` for static probes, `temporal.py`, `motion.py` and `transfer.py` for depth sequences. `contact.py` is the single-action suite. `board.py`, `sweep.py`, `stress.py` and `route.py` handle repeated goals. Files in `results/` in the development workspace are historical first-pass outputs, not required by the package. `expanded` preserves all scored methods. `release.py` is a maintainer tool. Its optional `--verify` creates a fresh directory under `rerun/` and uses local hard links for the large raw inputs.

## Evidence required before a robotics claim

The key unobserved outcome is paired physical success and contact for identical layouts under different **real acquisition policies**. Offline depth cannot reveal an unsampled wire or recover an unexecuted action. Acquire synchronized, registered regional scans, robot poses, action timestamps, force or contact traces, independent geometry and calibrated sensor response. Test whether a high-resolution patch actually costs less to obtain than a frame. See `PHYSICAL_PROTOCOL.md`. The absence of these measurements blocks the strong claim. It is not a general submission rule imposed by either journal.
