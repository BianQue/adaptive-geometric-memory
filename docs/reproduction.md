# Reproduce the core results

This guide covers the archived experiments. For the new manuscripts and experiments, use the [revision workflow](revisions.md) after the installation step below.

Run these commands at the top of a checkout or an extracted source bundle. Start with `python research.py check all`. Expect `706 study files match 0e92284` followed by four comparisons. A successful check of a negative result means the recorded comparison agrees, not that the hypothesis passed.

## Install one environment

The reference host runs 64-bit Windows and CPython 3.12.12 on CPU. Use Python 3.12 with `venv` and pip. Keep the environment active for the rest of the instructions. Use a short checkout path on Windows.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**POSIX shell**

```sh
python3.12 -m venv .venv
. .venv/bin/activate
```

If activation is unavailable, replace `python` below with `.venv/Scripts/python.exe` on Windows or `.venv/bin/python` on POSIX. The project uses CPython assertions. Leave `PYTHONOPTIMIZE` unset and do not pass `-O`.

Pick the file for the work you want. To install everything, use the next three commands verbatim. For just one row, replace `all.txt` with the file in that row and omit the second command unless training Inference.

| Task | File in `environments/` | Extra installation |
| --- | --- | --- |
| [Inference](../papers/inference/README.md) | [inference.txt](../environments/inference.txt) | CPU PyTorch, second command below |
| [Control](../papers/control/README.md) | [control.txt](../environments/control.txt) | None |
| [Sampling](../papers/sampling/README.md) | [sampling.txt](../environments/sampling.txt) | None |
| Typeset and compare PDFs | [papers.txt](../environments/papers.txt) | None |
| All of the above | [all.txt](../environments/all.txt) | CPU PyTorch |

```sh
python -m pip install -r environments/all.txt
python -m pip install --no-deps --index-url https://download.pytorch.org/whl/cpu -r environments/torch-cpu.txt
python -m pip check
```

The first install includes the dependencies of the pinned CPU wheel for Inference. The second installs only that wheel. The same files work with `uv pip install` and `uv pip check` in an active environment. No local `PYTHONPATH`, Rust compiler, external Typst executable, or previous training cache is needed for these workflows. Historical experiments have separate requirements.

## Run one paper

The commands below write to a fresh `rerun/` directory on every invocation. `check`, `fetch`, `build`, and `reproduce` also accept `all`. Fetching checks local archives and downloads only missing ones. See the [manual download procedure](data.md) for interrupted downloads, limited network access and disk space.

### Inference

```sh
python research.py reproduce inference
```

The [workflow](../papers/inference/experiment.py) regenerates V50 with 20 new fits using the original seeds. It compares six files and runs the separate choice audit. It then recreates the pursuit experiment and scale analysis (V37, V41), refits the neural models (V44, V46, V47), and checks their traces. A float32 near tie remains documented in the [V50 audit](../study/volume_results/v50/audit.txt). The independent double precision audit and the exact comparison of regenerated arrays answer different questions.

### Control

```sh
python research.py fetch control
python research.py reproduce control
```

The [workflow](../papers/control/experiment.py) enumerates the ring (V45), computes and audits the joint bounds (V51), and reconstructs the host comparison (V53) using recorded receipt times. It regenerates V42 and audits the scan decisions against raw beams. `decision_cost` measures clear distance forgone and also reads the archived V46 blocks for Inference tolerance sensitivity. V42 and V45 are regenerated in the workspace's `volume_results/` because downstream code reads those paths. No new timing trial is part of this command.

### Sampling

```sh
python research.py fetch sampling
python research.py reproduce sampling
```

The [workflow](../papers/sampling/experiment.py) checks the six compressed archives, decodes 2,406 depth frames, and validates the input and overlap manifests. It simulates 162 policy runs and checks the decisions and 1,555,200 labels against the original images. A matching `output/v52/decision.json` has `pass` set to `false`.

## Read or diagnose a run

Look for `Verified` and the printed path. The workspace contains `output/`, `run.log`, and, after success, `verified.json` with the executed commands, software versions and baseline. The archived controls used as inputs are separate from the output under comparison. CSV and JSON comparisons require identical bytes. NPZ comparisons require the same keys, dtypes, shapes and values. Compression metadata can differ. A missing, unexpected or unequal output stops the command. The last part of the failing subprocess log appears on screen.

If a file differs, keep the work directory. Check Python, package versions, CPU backend and platform against the [verification report](verification.md). A numerical difference on a different CPU needs investigation. Do not round the results or overwrite the archive to clear a failure. Raw archives may be linked into a workspace. Treat them as read-only. Each new attempt uses its own directory.

## Build and compare the papers

```sh
python research.py build all
```

Expect 11 and 5 pages for Inference, 11 and 9 for Control, and 3 for Sampling. Each build copies sources and figures into a new directory without any reference PDF. It compiles the selected sources and compares page dimensions, extracted text and rendered pixels. PDF metadata is not compared. The command uses the frozen figures. It does not regenerate plots or validate the scientific claims in the text. Fonts and renderer versions can affect a comparison.

For older placement, transfer, sensor and robot archive experiments, use the [historical reproduction guide](archive.md). The core commands do not execute every experiment in the archive.
