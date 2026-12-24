# A prospective test of retrieval under thrust changes

Local protocol after the pursuit results at fed5bce8b851a6264a90a64b0c7990a66ce540fa. Commit this file and the executable design before scoring. This is not an external preregistration. No rehearsal on a pilot or test draw, no replacement runs to improve a decision, no pooling with pursuit. Record any repair and whether scores were visible in README.md.

## Claim at risk

In pursuit the latest example gained ground against the nearest example after both full changes. A larger change produced a larger decline reliably only for the slowdown. Here actions generate their own training examples. Large excursions could make the old examples less similar and therefore protect retrieval. Alternatively, near hover the controller could repeatedly retrieve obsolete labels. A change can also make every adaptive controller look better against a fixed model. Test these possibilities with distinct comparators.

## Draws and dynamics

Use 24 independent blocks b = 0,...,23. NumPy PCG64 seed 7610000+b draws 96 independent nominal calibration velocities uniform on [-1,1] and then 96 Gaussian errors of SD .08. Fit an intercept and slope by least squares on measured thrust efficiency 1 - .06 x + error. Use this one fit in all 32 fresh trials in the block, with seeds 7620000+100b+j for j = 0,...,31. Each trial draws independent uniforms for initial altitude error [-.25,.25] m, vertical velocity [-.3,.3] m/s and persistent efficiency offset [-.06,.06], then 128 independent normal acceleration shocks of SD .45 m/s². No shared random draws across blocks. All arms and doses in a trial share these exogenous draws.

At 20 Hz hold a fixed altitude. Measure height error z and velocity v exactly. Set x = clip(v,-1,1) in m/s units. Efficiency is 1 + offset - .06 x + d. Command thrust u = clip((9.81 - 8 z - 4 v)/clip(predicted efficiency,.5,1.5),4,17) in m/s². Acceleration is u times true efficiency minus 9.81 plus shock. Advance velocity, then height using the new velocity, each with step .05. Infer the label (velocity increment/.05 + 9.81)/u for this x. A command at tick s supplies a mature label at s+1. Do not feed the true efficiency, offset, shock or dose to the learner except for the stated oracle.

Run a common nominal prefix on ticks 0 through 47, with no update at zero and one nearest update before each subsequent command. At 48 clone weights, buffer and plant before the next update. Set d to 0 (sham), -.15, -.30, +.15 or +.30 throughout ticks 48 through 127. These are increments in efficiency, not relative changes in each trial. No change detector. Retain every tick and trial. No terminal condition. The model is a vertical point mass in open air, not a flight safety test.

## Interventions

Every active policy takes one step per command on half squared prediction error with rate .22 and features (1,x) of the selected example. Use its own buffer and subsequent path. Query with current x. Break equal absolute distances toward earliest tick. No cost matching for search.

- N continues unrestricted nearest retrieval.
- L uses the latest mature label.
- F freezes coefficients and continues observation and feedback.
- C uses nearest among the last 12 mature labels.
- O uses N's rule on its own path but adds d to the selected label when s < 48 and t > 48. Repair starts only when the first changed label could have arrived. Do not edit the stored value. This privileged intervention preserves a selected observation's noise and feature at the instant of correction. Later trajectories and selections may differ. Sham O must equal N.

## Analysis and decision

Loss is mean absolute updated height error over all 80 branch ticks, in mm. Compute paired differences and average within block before inference. Denote losses by arm letters. Define G = L - N, B = F - N, D(d) = G(d) - G(0). Negative G means worse than latest and negative B means worse than freezing. A decline in G alone implies neither. Define H(d) = (N - C)(d) - (N - C)(0) and R(d) = (N - O)(d), equal to its sham contrast. H measures attenuation by the cap. R tests the value of correcting obsolete labels under feedback.

The primary transfer gate requires negative D at both full doses AND negative D(full) - D(half) for both signs. Each of the four must pass. A failed component defeats the joint claim. Report full-dose replication separately from the dose comparisons. No assertion of continuous monotonicity. Secondary tests in each direction are negative D(half), negative G(full), two-sided B(full), positive H(full) and positive R(full). The last test is positive G(0), required together with both full G tests for direct reversal. All 15 belong to one Bonferroni family at .05. No switch to a favorable scale or endpoint.

For one-sided alternatives test that the probability of the specified strict sign exceeds .5 by the exact upper binomial tail with n=24 and p=.5. Count ties against the alternative. For B double the smaller of the two directional tails and cap at one. Thus 19 favorable blocks suffice one-sided and 20 two-sided. Report both sign counts, raw and corrected probabilities, means, ranges and descriptive pointwise Student 95% intervals for block means. Signs test repeatability over fresh fits with 32 trials each, not the mean or individual flights. Also report losses, counts of pre-change selections, saturation and update counts. These diagnostics carry no further tests. Do not drop failed hypotheses. Treat missing rows, nonfinite values, a broken intervention or failed replay as invalidating evidence until explained and corrected.

## Verification

Emit calibration coefficients, trial-level paired losses and diagnostics, block contrasts and all tests. Recompute all artifacts from seeds and compare exact bytes under the locked environment. Check an independent scalar implementation on the first trial of every block, dose and arm, including selection counts, saturation and loss within 1e-7 mm. Rebuild contrasts and sign decisions independently. Preserve the first outcome even if the primary gate fails.
