# Use the historical archive

The [study tree](../study/) is the original project at `0e92284`, including the original README and scripts. Paths and commands in those documents refer to that tree as their project root. Use [current installation instructions](reproduction.md) for the paper workflows. Historical commands can create or replace tables and PDFs, so run them in a working copy.

```sh
python research.py archive
```

Change to the printed `rerun/archive-...` directory. It contains the 706 pinned files, including the hidden Git settings, but no Git database, environment or downloaded sensor data. Keep your environment active. Put any required data under `data/` in that copy. The old `release.py` packages the historical layout only. For new releases see [development](development.md).

| Evidence | Starting point |
| --- | --- |
| Original spatial witnesses, depth reads and planning | [Original README](../study/README.md), [robot data](../study/ROBOT_DATA.md), [workload](../study/WORKLOAD.md), [planner](../study/PLANNER.md) |
| Geometry and simulated dynamics through V26 | [Combined draft](../study/manuscript.pdf) and [design notes](../study/VOLUME.md) |
| Frozen histories and sensor experiments through V33 | [Split studies](../study/SPLIT.md) and [motion](../study/MOTION.md) |
| Service, model classes and feedback bounds through V40 | [Revision protocol](../study/REVISION.md) |
| Scale, feedback, model refits and transfer through V49 | [Attribution protocol](../study/ATTRIBUTION.md) |
| Focused evidence through V53 | [Original verification guide](../study/FOCUS.md) and [all result directories](../study/volume_results/) |

Study identifiers are stable. A local protocol commit documents ordering, not third-party preregistration. A repeated host run is a new observation. To make one, install the Control environment, create a fresh historical copy and run `python v53.py rerun/new-host` in that copy. The one-argument form measures the current host. The paper workflow always uses the two-argument verification form.

The archive preserves historical environment examples, including local `PYTHONPATH` overrides. The new Inference workflow installs CPU PyTorch in its environment instead. Historical `focus_verify.py --core` omits Sampling and still requires the scans. Use the [current instructions](reproduction.md) for independent entry points.
