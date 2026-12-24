# Evidence for the three revised manuscripts

The [research plan](revision-plan.md) and [decision log](decisions.tsv) separate a successful computation from a successful scientific prediction. This revision leaves the 706 files in `study/` at their original tree. The local locks document version order. They provide no external timestamp or independent registration.

## Reproduce the revision

Follow [environment setup](reproduction.md) in a fresh Python 3.12 environment. For these revisions install `environments/all.txt`. The CPU Torch wheel is needed only for retraining the original neural models. Use the [data guide](data.md) for the laser ZIP and six TUM recordings. The full sequence is:

```sh
python research.py check all
python research.py fetch all
python research.py revision all
python research.py manuscript all
```

For individual runs substitute the study name for `all`. Skip `fetch` for Inference. Control needs `control.txt`, Sampling needs `sampling.txt`, and the new Inference runs need `numeric.txt`. Building papers separately needs `papers.txt` and the fonts named in the sources, including Arial. The reference machine uses Windows and CPython 3.12.12. Other numerical libraries or font versions may differ. An exact comparison rejects a mismatch even when its scientific importance is unclear.

Every replay uses a new directory under `rerun/`. The runner stages the original inputs and relevant snapshots. Sampling reconstructs its arrays from the compressed recordings and checks the input manifest. Each audit reads new outputs. A final comparison requires the exact output set and identical bytes. Inference uses archived pursuit priors and fits new hover priors. To retrain pursuit as well, install the original Torch environment and run `python research.py reproduce inference`. PDF checks compare page sizes, extracted text and rendered pixels rather than creation timestamps.

## Read the claims

| Comparison and local lock | Evidence unit and decision | What still limits the conclusion |
| --- | --- | --- |
| [Hover](../papers/inference/revision/protocol.md) `3afebcb` | [24 calibration blocks](../papers/inference/revision/results/tests.csv). Both shifts and dose contrasts passed. The unchanged reversal condition failed. | A scheduled additive step in a point mass makes the privileged label correction exact. No online detector was tested. |
| [Yoked schedules](../papers/inference/yoked/protocol.md) `9cd19fb` | [20 historical blocks](../papers/inference/yoked/results/loss.csv). The matching criterion passed only for slowing. | Donors select indices, not labels. The exogenous clock is shared. |
| [Disturbance memory](../papers/control/revision/protocol.md) `5649756` | [208 finite layers](../papers/control/revision/results/layers.csv). No omission by the outer methods. Three of six primary cases met the joint precision and record goals. | Source records do not measure runtime or memory bytes. Positions inside a bound can lack a witness. |
| [Single burst](../papers/control/recovery/protocol.md) `9cd19fb` | [75 reused scan windows](../papers/control/recovery/results/ticks.csv). Retention restored service. Its geometric loss increased at MIT. | Four phases repeat each window. An injected burst does not measure natural arrivals. |
| [Paid supervision](../papers/sampling/revision/protocol.md) `eb75198` | [Six reused movies and 120 simulated episodes](../papers/sampling/revision/results/units.csv). The joint improvement margin failed. | Identifying a one-step mean on logger states does not identify the autonomous policy value. |

## Protocol deviations and independent checks

Three experiments committed an executable and a protocol before scoring. The two secondary interventions at `9cd19fb` committed only their written rules before scoring. Their scripts followed the results. This departed from the [original plan](revision-plan.md). Treat them as secondary analyses of known data. An independent automated reviewer reran both. The bytes agreed. Rerunning cannot establish chronology or independence.

The Control protocol at `5649756` lost superscript twos in the text of both grid polynomials. The same commit's executable used squares. The current protocol discloses the text correction. Later integration edits bind Python loop variables explicitly, update formatting and separate revised PDFs from the historical build. No scientific threshold or data split changed.

## What remains open

The revisions offer internally replayed evidence. No external group has reproduced these new runs. The next informative evidence would use a separately selected plant and an unknown change for Inference, a measured service process driven by motion for Control, and independently collected streams for Sampling. The exact proofs have narrower assumptions than those settings. Publication decisions require scientific review beyond these execution checks.
