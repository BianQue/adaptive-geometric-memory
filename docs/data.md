# Prepare the experiment data

Run commands from the project root with Python 3.12 and assertions enabled. Compressed input paths start at that root. Decoded arrays live in the printed Sampling workspace. Keep the archives compressed. The readers open them directly.

| Experiment | External data | Other inputs |
| --- | --- | --- |
| Inference V50 | None. Seeds generate the training and test streams. | The archive audit needs NumPy. Retraining needs NumPy, SciPy, CPU PyTorch `2.8.0+cpu`, and the bundled replay module. |
| Control V51 | None. The ring and grid are synthetic. | The independent check imports NumPy and SciPy through V45 and reads its reference `sets.csv`. |
| Control V53 | None for receipt replay. Seeds generated the layouts. | NumPy, SciPy, and psutil. Timings depend on the host and its load. The retrospective analysis needs the scan ZIP, V42 `windows.csv`, and V46 `blocks.csv` and `block0.npz` through `block7.npz`. |
| Control V42 | One ZIP of laser scans. | NumPy. The audit also reads the V34 reference files `inputs.csv` and `ticks.csv`. |
| Sampling V52 | Six TUM archives for preparation and the independent audit. | Requests, NumPy, Pillow, and SciPy. Replay reads the decoded arrays. |

## Fetch the Control scans

```sh
python research.py fetch control
```

For manual setup, save Bonn's [2dslam.zip](https://www.ipb.uni-bonn.de/html/projects/kuang2023ral/2dslam.zip) as `data/planner/2dslam.zip`. Expect 3,871,684 bytes and SHA-256 `ce1971c8bb414bad95c194d161927b1f15a05ca6c488e7a0a15ec6925103765c`.

Use the converted archive from the [IR-MCL data guide](https://github.com/PRBonn/ir-mcl/blob/main/PREPARE_DATA.md). V42 and the retrospective command analysis read `fr079/test.json`, `intel/test.json`, and `mit/test.json`. The original robot logs have a different format. You do not need `ipblab.zip`.

[Bonn's 2D laser catalog](https://www.ipb.uni-bonn.de/datasets/) credits Cyrill Stachniss for Freiburg 079, Dirk Hähnel for Intel Research Lab, and Mike Bosse and John Leonard for MIT Killian Court. The ZIP contains no license file, and the conversion guide gives no redistribution terms. Check with the data providers before redistributing the scans.

## Fetch the Sampling recordings

```sh
python research.py fetch sampling
```

For manual setup, follow each link and save the archive at the path shown. The six downloads total 3,142,852,618 bytes. Allow another 1.48 GB for decoded arrays. Keep the `.tgz` files for the audit.

| Local path and original download | Bytes | SHA-256 of compressed file |
| --- | ---: | --- |
| [`data/v52/xyz.tgz`](https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_xyz.tgz) | 448,204,271 | `a0236d97b8c30cd93b653656d2b6c293ff7c982a4130ef2a1a8beecdb124ef98` |
| [`data/v52/rpy.tgz`](https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_rpy.tgz) | 410,268,381 | `78103722a25873dbbb4de027eaa8c810a6382100691f02b6cf95c3adc91c4ac1` |
| [`data/v52/360.tgz`](https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_360.tgz) | 417,954,230 | `c4a4d631a2b23042df3de184bcc39267de251c4a78d65c7afca76805831a4e97` |
| [`data/v52/desk2.tgz`](https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_desk2.tgz) | 349,445,005 | `a569e4cb453a3cd9285bc985fcb109e65f055c75b33a4b155acd9a68d96b77d2` |
| [`data/v52/floor.tgz`](https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_floor.tgz) | 734,599,281 | `16f8e7f13e0fc3983711b5d9db8ee663c73a5e29225b64dbe5ccaa9257e082bb` |
| [`data/v52/room.tgz`](https://cvg.cit.tum.de/rgbd/dataset/freiburg1/rgbd_dataset_freiburg1_room.tgz) | 782,381,450 | `5ace47a1d2e53696bc939a84999293a04a7226958e848a609666691fd3cc38da` |

Credit Jürgen Sturm, Nikolas Engelhard, Felix Endres, Wolfram Burgard, and Daniel Cremers, [A Benchmark for the Evaluation of RGB-D SLAM Systems](https://doi.org/10.1109/IROS.2012.6385773), IROS 2012. The [TUM RGB-D benchmark](https://cvg.cit.tum.de/data/datasets/rgbd-dataset#license) releases the data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) unless otherwise stated. When sharing the tiles, credit the authors, link the license, and describe these changes:

1. Take the first 401 depth PNGs in each Freiburg 1 recording by timestamp. Frame zero initializes the cache.
2. Convert the [16-bit depth values](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats) to millimetres by integer division by five. Keep zero for missing depth.
3. Split each 640 by 480 frame into 192 tiles of 40 by 40 pixels in row order. In the Sampling workspace, each `data/v52/<scene>.npy` holds a `uint16` array of shape `(401, 192, 1600)`.

The V52 `inputs.csv` records all 2,406 timestamps, member names, and PNG hashes. Preparation and audit compare these hashes with the earlier `motion_blocks`, `coverage_check`, and `voxel_service` input lists. Keep those lists with the results. You do not need the earlier recordings.

## Verify the downloads

Run the command for the data you fetched. Compare each printed digest with the SHA-256 above. These are the project's reference hashes for the original compressed bytes. If a digest differs, replace that archive with the linked source before running the experiment.

```sh
python -c "import hashlib; print(hashlib.file_digest(open('data/planner/2dslam.zip','rb'),'sha256').hexdigest())"
python -c "import hashlib, pathlib; [print(p, hashlib.file_digest(p.open('rb'),'sha256').hexdigest()) for p in (pathlib.Path('data/v52', s+'.tgz') for s in 'xyz rpy 360 desk2 floor room'.split())]"
```

After `reproduce sampling`, change to the printed Sampling workspace under `rerun/`. Only this example runs there. Compare its output with `tiles_sha256` for `xyz` in the [recording manifest](../study/volume_results/v52/archives.json). This hash covers the array bytes without the `.npy` header.

```sh
python -c "import hashlib, numpy as np; print(hashlib.sha256(np.load('data/v52/xyz.npy', mmap_mode='r', allow_pickle=False)).hexdigest())"
```
