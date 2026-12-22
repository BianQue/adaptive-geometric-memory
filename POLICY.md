# Exploratory geometry routing. Fixed before new seed results.

The first board study exposes a locality interaction. Test whether the
agent can use this without seeing the fine sensor output. One batch
contains eight tasks and known candidate coordinates. This is a batch
planner, not a future-blind online policy. All methods receive the same
batch, coarse depth and 65,536 extra samples. Precompute the fraction of
distinct fine tiles among the eight first coarse-admissible footprints,
excluding tasks with no such footprint. Predict that low fractions favour
summary reuse. Select a single threshold by maximizing total successful
executions less one extra unit per contact, using existing 64 paired
boards under both locality regimes. Ties use the smaller threshold.

Evaluate fixed uniform, fixed summary and the threshold router on 128
new board seeds (92001–92128) in each regime, plus a transition workload
in which half the tasks draw new goal sites, and a below-pitch transfer
of this transition. Use the same seeds across conditions, separate
training/testing by board, randomize nothing after looking at the test.
Count outcomes by board, give paired bootstrap intervals on the combined
three nominal regimes, and report contact and success separately.
The cost is chosen for illustration. No claims for different loss functions
or physical safety. The two fixed policies generate potential outcomes in
the simulator. Replay the deterministic routing choice without charging
both policies' sensing, and verify against a single-policy execution.
