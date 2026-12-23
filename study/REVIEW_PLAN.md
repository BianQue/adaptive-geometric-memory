# Additional tests after external model critique

No policy changes to the original test. Report all outcomes. On TUM desk
compare stale min4, old archive with old index, and a camera-pose warp
of the old archive, using actual depth timestamps and interpolated ground
truth poses. Unproject with the nominal registered fr1 intrinsics, forward
splat with z buffering, unknown gaps stop. This control measures a whole
warped-view prediction. It changes sampling and is not a constant-cost fix.

Check `zeros` vs `point10` on fr1/plant and fr3/cabinet. Each trajectory is
one held-out example. Use every tenth frame in timestamp order and the
same 64 near probes. Do not treat these as independent frame replicates.

Use the board seeds and budget unaltered. Add a single local 256-square,
0.5 mm scan centred at the first requested goal, abstaining outside.
Stress the same controllers with 0.20 mm wide slivers and separately with
an offset and uncorrected height-dependent horizontal misregistration.
Use a paired simulation with identical candidate sets. Report contacts as
failures, do not discard capped or unanswered tasks.
