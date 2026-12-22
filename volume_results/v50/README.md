# V50 archive

Protocol lock 831fe75 preceded scoring. From the repository root in PowerShell, use a fresh destination for a full rerun. The audit alone needs only NumPy and the archive.

```powershell
$env:PYTHONPATH = "$(Resolve-Path rerun/torchcpu);$(Resolve-Path rerun/extra)"
.venv/Scripts/python.exe v50.py rerun/v50
.venv/Scripts/python.exe v50_stats.py rerun/v50
.venv/Scripts/python.exe v50_audit.py rerun/v50
.venv/Scripts/python.exe v50_audit.py volume_results/v50
```

Scoring used torch 2.8.0+cpu, NumPy 2.5.5 and SciPy 1.18.1. The scorer calls V44 training and the upstream similarity function. For each block and regime it checks one stream against V47 with the original buffer and again with older records removed at each post-switch tick. The reference CSV records maximum forecast discrepancies in metres. The steps archive stores 20 prior vectors and label endpoints indexed by block, stream and query starting at tick 11 for unrestricted retrieval and 64 for capped retrieval. Before 64 all policies share the unrestricted choices. The episodes CSV gives four losses in mm per stream and regime. See V50.md for the contrast definitions. In tests.csv a blank decision marks a descriptive quantity. The dose rows subtract the half shift from the full shift.

The independent audit reconstructs the decisions and outcomes from the archived priors, without refitting them. At half fast seed 510938 and tick 72 the double precision nearest label was 70. A separate upstream ReplayBuffer check found identical float32 similarities of 0.9624306559562683 for labels 70 and 72. The upstream full buffer selected 72 and the 12-label buffer selected 70, matching the archive. The audit reports this discrepancy and uses the recorded choice for the update.
