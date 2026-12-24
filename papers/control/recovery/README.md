# Full admission after initialization

The [protocol](protocol.md) and [18,000 demand records](results/ticks.csv) accompany the [Control manuscript](../revision/paper.pdf). Run `python research.py fetch control` and `python research.py revision control` from the root. A targeted replay uses the same verified ZIP and a fresh directory:

```sh
python papers/control/recovery/run.py rerun/new-burst
python papers/control/recovery/audit.py rerun/new-burst
```

Each `site,window,phase` contributes 15 demands under each of two binary interventions. `burst=1` admits all sectors on tick 4. `loss` is the fresh best clear prefix less the issued prefix in 5 cm bins. The audit reconstructs every row from beams, checks every retention bound, and recovers the 4,800 archived V42 decisions separately.

Retention missed 1,244 of 4,500 burst-arm demands. Rollback missed 3,600. Within the window every retained map recovered, and no rollback map did. The geometric loss under retention was smaller in 133 paired schedules, equal in 80 and larger in 87. The MIT sum rose by 72 bins. The requirement of improvement at each site failed. The 300 schedules use 75 windows, with only five MIT windows. No-burst controls never missed. These counts are based on map repairs, not milliseconds.

Commit `9cd19fb` records the written comparison before scoring. It does not contain the executable. The runner and checker were committed after the scores were available. This departs from the intended executable lock. Both use previously inspected inputs.
