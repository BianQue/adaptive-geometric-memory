# Prospective protocol, 22 December 2026

This is a local, time-ordered analysis plan. It is not a public registration.

**Scope.** Is a small spatial witness useful when a robot asks whether a
specific swept volume is clear? With a retained range archive, can a robot
read less fine geometry for the same decision? This tests a geometric
mechanism in the proposed architecture, not neuroscience or a general model.
No training on test labels. No claim of a priority date.

1. Check nearest work and primary records. Acquire every left perfect 2014
   Middlebury disparity and every ETH3D two-view training disparity. Log
   missing scenes. Use actual measurements, synthetic actions. Each archive
   stores camera-axis depth in integer mm. Treat invalid returns as unknown
   (stop), depths at or beyond 32767 as out of range. Limit actions to shorter
   distances. Do not call a negative depth test a measured collision.
2. Build an independent dense decision oracle first. A query is the union of
   camera-ray segments to a specified depth inside a digital disc. Evaluate
   all pixels of that footprint. Exact methods must agree for every query;
   one discrepancy invalidates the run. The fine unit of access is a 16x16
   tile. Cold cache for isolated queries. Dense archive and acquisition cost
   are shared, not erased. No wall-clock speed claim.
3. Compare 64 bits per tile: four exact 8x8 minima; more cells with quantized
   depths; fewer depth bits with explicit closest-point locations; an
   adaptive code preserving all four exact minima and spending spare bits
   on location. Include a no-index local baseline, no-read ablation, and
   global reference. Separate index evidence from query order. Use the
   same ranking for the focal comparison, no privileged information.
4. Generate 512 paired queries per scene, independent uniform centres and
   radii 5, 11, 23, 47 pixels, balanced short/long probes near the centre
   depth. A private generator may read depths to generate challenges.
   Algorithms see query parameters only. Use a second centre-independent
   depth distribution as a stress test. Seeds fixed by scene and split.
   Primary endpoint: per-scene mean number of cold fine tiles read to decide
   exactly; report paired differences, scene bootstrap 95% intervals
   (10,000 draws). Report zero-read rate and success/stop mix, budget
   curves, and failures. Cluster by acquisition family where repeats occur.
   Evaluate each corpus separately. No pixel-level significance tests.
5. H1: adaptive exact+location reduces mean fine reads vs four exact minima
   by at least 10% on each corpus with upper 95% paired difference below
   zero. H2: it beats every equal-byte comparator on both corpora. If
   false, report that and test why on a separate workload. Mark all
   outcome-driven changes exploratory. Test thin obstacles, missing
   data, stale memory and geometric mismatch. Measure cost in tile reads
   and bytes, not imagined energy savings.
6. Connect sparse memory, counterfactual action tests, local reconstruction,
   execution in a physics engine and feedback. Report mismatch to contact
   separately from equivalence to a depth decision. No physical trial
   inferred from a simulator. Supply a numerical counterexample to any
   overstrong claim. Re-run from packaged code, check citations, figures and
   article, obtain independent critique and record disposition.
7. Exit: a defensible novel result, reproducible artefacts, credible
   external task validation, and no unresolved essential review objections;
   otherwise exhaust feasible alternatives and state the specific missing
   hardware, measurements or experimental facility. A positive H1 is not
   sufficient for a journal claim.
