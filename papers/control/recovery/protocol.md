# When does retaining repairs help after initialization?

This is a new intervention on the already studied V42 laser windows. It does not test an unseen site. The local design lock precedes this particular scoring run. The three recordings constrain the claim to these traces. Four phase rotations of a window are sensitivity conditions.

## Contrast

Compare retention of the in-budget repairs with atomic rollback after a single full admission. Does retention reduce missed complete replies **and** reduce fresh-direction loss on each site? A forced direction change can be harmless and a stale held command can outperform a newly issued one. The two comparisons can disagree. The gate requires both strict inequalities in each of three sites with all four rotations pooled, no missed reply in the no-burst controls, and complete recovery within the calculated bound for retention. One tied site fails the gate. Report every window including zero-exposure cases, site totals, paired better/tied/worse counts and the largest failure. Use integer counts and distance bins, without significance tests or an implied device threshold.

## Design

Use the pinned 2dslam.zip, test split, the same 75 disjoint 16-scan windows, 32 consecutive sectors, V42 nearest valid beam bins, six central sectors and the original service rotations (6,9,7,10). Use a fully initialized admitted map equal to scan zero. Do not charge or score the initial build. The first held command maximizes the initial clear prefix. Score ticks 1 through 15. Admit four sectors per tick in the original rotating order, reversed in odd windows. At tick 4 replace the admission by all 32 sectors in the burst arms. Do not reset the sweep. Sham arms keep the ordinary admission. The two write policies see identical inputs. Repair in ascending sector order. Deliver only for full validity, otherwise repeat the preceding direction. Rollback discards every write of a failed call. Count each triggered miss and every later miss until the horizon. First return delay is zero on immediate delivery and 12 on no return. The latter is a restricted delay, not a measured recovery. Report the six-fresh-sector rule separately as a different output contract. No new wall-clock threshold.

For each issued direction, the loss is the best current clear prefix less the prefix for the issued sector, in 5 cm bins capped at 60. Stop earns zero. Use the priority 15,16,14,17,13,18 and stop if no bin is clear. Primary loss sums all 15 demands, including holds. Record chosen-direction changes and recovery delay. Recompute directly from the beams with a second cache representation and check a cold-start V42 control.

## Prediction before running

On each sham release at most four slots change and capacity is at least six. Hence neither policy can miss by induction. For a burst at t=4, a sufficient return delay is the smallest j for which the capacities from 4 through 4+j sum to at least 32+4j. An unserved prefix would otherwise have retained every repair and exhausted the possible debt. With these rotations the worst sufficient delay is seven. After a complete reply no later miss is possible under four admissions. Rollback has no analogous cumulative guarantee. The priority comparison concerns a finite workload surrogate. Recordings are unaffected by steering.
