# When a spatial witness saves a depth read

[论文 PDF](manuscript.pdf) · [论文源文件](manuscript.typ) · [实验结果](expanded/) · [复现步骤](#reproduce) · [审稿与回复](REVIEW.md) · [实物实验方案](PHYSICAL_PROTOCOL.md)

This repository accompanies a computational study of adaptive geometric memory. It includes the manuscript, depth-query and MuJoCo experiments, per-query results, and scripts for reproducing the figures. The paper is a research draft and has not been submitted.

**状态：可复现的计算研究稿，未投稿。** 这项实验研究的是固定容量的几何记忆，和一台模拟设备如何在粗扫与局部精扫之间分配有限采样。没有训练通用世界模型，也没有进行机器人实物试验。

[首轮计划](PROTOCOL.md)之后，依次追加了[编码修订](FOLLOWUP.md)、[连续任务](BOARD.md)、[审稿补充实验](REVIEW_PLAN.md)和[策略选择](POLICY.md)。这些计划没有公开注册。[决策日志](decisions.tsv)记录哪些设计受前一轮数据影响。[文献记录](source_records.json)保存检索到的原始书目信息，部分是查重时读过但未在正文引用的预印本。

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
.venv/Scripts/python typeset.py
```

On POSIX replace `.venv/Scripts/python` with `.venv/bin/python`. Package availability, matplotlib SVG and floating-point equality on other platforms are not verified. Omit `--fetch` if the raw files already exist. `reproduce.py` checks 51 SHA-256 input records, extracts ETH3D, verifies the codec and counterexamples, regenerates all experiments under `rerun/clean`, compares 67 outputs to `expanded` and writes `verification.json`. It compares decompressed CSV bytes and SVGs, not gzip timestamps or PDF metadata. For a quick test without network access run `.venv/Scripts/python checks.py`. Running `statistics_report.py` and `figures.py` reads the bundled results; that alone does not replicate acquisition or decisions.

The tested pipeline uses `acquire.py` for [Middlebury 2014](https://vision.middlebury.edu/stereo/data/scenes2014/) and [ETH3D](https://www.eth3d.net/datasets), `tum.py` for [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download), `experiment.py` for static probes, `temporal.py`, `motion.py` and `transfer.py` for depth sequences. `contact.py` is the single-action suite. `board.py`, `sweep.py`, `stress.py` and `route.py` handle repeated goals. Files in `results/` in the development workspace are historical first-pass outputs, not required by the package. `expanded` preserves all scored methods. `release.py` is a maintainer tool. Its optional `--verify` creates a fresh directory under `rerun/` and uses local hard links for the large raw inputs.

## Evidence required before a robotics claim

The key unobserved outcome is paired physical success and contact for identical layouts under different **real acquisition policies**. Offline depth cannot reveal an unsampled wire or recover an unexecuted action. Acquire synchronized, registered regional scans, robot poses, action timestamps, force or contact traces, independent geometry and calibrated sensor response. Test whether a high-resolution patch actually costs less to obtain than a frame. See `PHYSICAL_PROTOCOL.md`. The absence of these measurements blocks the strong claim. It is not a general submission rule imposed by either journal.
