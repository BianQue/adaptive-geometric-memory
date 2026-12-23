> This record describes the first split at `30f66c5`. See [the current revision](REVISION.md) for V34–40, the revised PDFs and the detached depth sampling note.

# Reproducing the two manuscripts

The [control study](control.typ) and [motion study](inference.typ) share a typesetting file, not an experimental endpoint. The [V1–26 manuscript](manuscript.pdf) is preserved under SHA-256 `b89f12e6ee97deb0b93ce73899579c4caf32322c18360c02c99f7160693824c3`. Earlier protocols and reproduction commands remain in [VOLUME.md](VOLUME.md). No raw camera images are shipped. All revisions here use local protocol commits, not third-party preregistration. See the [decision log](decisions.tsv).

| Study | Prospective specification / implementation | Evidence and decision |
|---|---|---|
| V27 | `2ee8b9b` / `8a8dab9` | [AR vs controls](volume_results/motion_learn/tests.csv). Passed only the stated simple-control comparison. |
| V28 | `2ee8b9b` / `8a8dab9` | [Refresh](volume_results/motion_blocks/summary.csv). Failed on every TUM prefix and the UW mean. |
| V29 | `50f21a0` | [Natural](volume_results/service/summary.csv). Failed. No pure remote exposure. |
| V30 | `f8a1c35` | [Paired history](volume_results/control_pairs/summary.csv). Failed. Only three recordings met criterion. |
| V31 | `f8a1c35` | [Coverage](volume_results/coverage_check/summary.csv). Failed against greedy on walking xyz. |
| V32 | `9f56bc6` | [Voxel updates](volume_results/voxel_service/summary.csv). Failed. No paired delivery difference. |
| V33 | `79cb232` / `d49dd64` | [Matched prefixes](volume_results/motion_prefix/tests.csv). Failed on both rate assignments. |

## Inputs and environment

Use Python 3.12 with `volume-requirements.txt`, Rust for V32 and a local filesystem supporting hard links for the extraction test. Use a dedicated environment and enable assertions. Ctrl and inference PDFs can be built without images from the cameras. Commands below run in the repository root. The Windows test used CPython 3.12.12, Rust 1.99.1 and the host recorded in [V32 metadata](volume_results/voxel_service/host.json). The counterfactual was computed outside the clock; random call order and three repeats cannot remove all cache warmth or host noise. No replay had a physical frame queue or a controller driving the sensor.

```text
python -m pip install -r volume-requirements.txt
python motion_fetch.py
python -c "from workload_data import ROOT, WASHINGTON, fetch; ROOT.mkdir(exist_ok=True, parents=True); list(map(fetch, WASHINGTON))"
python sensor_audit.py
python prefix_audit.py
python service_bounds.py rerun/new-bounds
python paired_diagnostics.py rerun/new-diagnostics
python split_figures.py
python split_typeset.py
python release.py
python split_verify.py
```

TUM RGB-D SLAM, Sturm et al., IROS 2012, [benchmark and attribution](https://cvg.cit.tum.de/data/datasets/rgbd-dataset), [depth format](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats), CC BY 4.0. V28–32 use the Freiburg 3 walking and sitting static/xyz archives, integer floor of depth divided by five to obtain millimetres, zero missing. Consecutive blocks 0–159, 160–319 and 320–639 share recordings. The UW v1 [RGB-D Scenes README](https://rgbd-dataset.cs.washington.edu/dataset/rgbd-scenes/README.txt) specifies millimetres and zero missing. Use the eight source tar files listed in `workload_data.py`; earlier studies inspected sparse pairs. See [motion inputs](volume_results/motion_blocks/inputs.csv), [coverage inputs](volume_results/coverage_check/inputs.csv) and [voxel inputs](volume_results/voxel_service/inputs.csv) for file and archive hashes. Inputs are read directly from local archives. Do not redistribute the source movies with this project.

## Interpretation of the checks

`sensor_audit.py` checks all 3,328 distinct frame hashes, V27 endpoint accounting and paired intervals, V28/V31 selected-block reconstructions from random-access histories, and sensor timing summaries. It reconstructs planar fields via separable integer minima, and the V32 endpoint lattice and every queried stencil with explicit offsets. It does not remeasure a clock. `prefix_audit.py` checks all V33 trace prefixes, divergence and intervals. `service_bounds.py` enumerates short scalar systems and checks trace accounting and the precontact comparator, not closed-loop stability. `paired_diagnostics.py` uses the production voxel proposal rule for retrospective fixed-position comparisons. `split_verify.py` extracts the package into a new ignored directory, locally hard-links the original archives, reruns V27, V28, V31, V33 and both bound tables, compares CSV bytes and decompressed traces, then runs the sensor audit. The release test is not independent replication. Raw measurement rows remain in the source archive. Run new timing measurements separately, with fresh destination names:

```text
python service_replay.py rerun/new-natural
python control_pairs.py rerun/new-pairs
python voxel_service.py rerun/new-voxel
```

V29 and V30 clock mask formation, distance work and choice, excluding file decoding. V32 includes projection, support maintenance or morphology and choice. `local` and `remote` in the V32 trace always refer to the incremental probe's pre-state. A paired row resets to that pre-state on each tick. Its cumulative tracking score must not be treated as a separate continuous trajectory. The V30 shadow cursor is continuous but cache initialization is per pair. For the V32 exact-footprint diagnostic, the previous map is queried at the current pre-state with the current waypoint. The query-bit, proposal-change and move-available counts have different meanings. `valid_mm` is a capped conditional mean among jointly valid pixels, not an uncapped range error. The new sensor tests do not evaluate natural incidence of synchronized 23-plane transitions or a physical safety claim.

## Next decisive test, not run

A calibrated depth camera, embedded compute target, real task releases and a simulator or robot whose state actually determines the next view are needed for the proposed physical extension. Record release, start, completion, preemption, retained work, proposals and issued commands on the same monotone clock. Fix the period from the device and actuator contract before timing. Compare write policies at identical local queries and use a replay of delivered actions to test mediation. Preserve late and censored episodes. Do not choose an interval between measured runtimes. First verify a real sensor interface using [the physical protocol](PHYSICAL_PROTOCOL.md).
