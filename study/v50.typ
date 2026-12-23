#import "paper_style.typ": data, caption
= When does the latest label beat retrieval?

After either full change in target dynamics, the cart tracked more closely when it learned from the latest available label than when it retrieved the nearest input. The gain from retrieval fell relative to sham in all 20 independent repetitions. A milder slowdown gave a different result.

== Repeating the entire fit

Each block used a fresh initialization, 16 new nominal training streams and 64 new test streams. Each test stream supplied the same noise and waypoints to all policies and regimes. Through tick 63, each block used the same retrieval procedure as the preceding experiment, with its own fitted network. We then froze the weights or took one gradient step per tick using the latest label, the nearest input in the full history, or the nearest among the last 12 mature examples. Half shifts moved both target coefficients halfway from sham to their full-shift values.

#data(([Regime], [Over freeze], [Over latest], [Change vs. sham], [95% interval], [Falls]),
[Sham], [−0.53], [0.93], [—], [—], [—],
[Half slow], [−0.03], [1.79], [0.86], [0.10 to 1.62], [6/20],
[Slow], [2.01], [−1.86], [−2.79], [−3.43 to −2.16], [20/20],
[Half fast], [−0.11], [−2.45], [−3.39], [−4.10 to −2.67], [20/20],
[Fast], [0.61], [−3.00], [−3.93], [−4.61 to −3.26], [20/20])
#caption[*Mean reduction in separation with unrestricted retrieval, mm.* Positive gains favor retrieval. Change subtracts the paired sham gain over latest. The last columns give pointwise Student intervals for the mean change across blocks and the number of blocks with a negative change.]

We specified 13 one-sided exact sign tests before scoring. Bonferroni correction at 0.05 required at least 17 of 20 block means in the specified direction. Both primary declines passed, each with adjusted $p = 0.0000124$. Retrieval lost to latest in all blocks under both full shifts, but won in only 14 in sham. The reversal therefore failed the specified test. Retrieval beat freezing in 20 slow blocks and 15 fast blocks.

At half shifts, the decline passed only for the faster target. Moving from half to full slowdown reduced the gain in all 20 blocks, by 3.65 mm on average. For speedup the mean reduction was 0.55 mm, with only 15 declines.

== Restricting the age of the label

Under full slow and fast shifts, the median selected label was 39 and 45 ticks old, respectively. Of 163,840 queries per regime, 59,228 and 71,412 selected labels from before the switch. Restricting age to 11 ticks reduced these counts to 402 and 505. The cap reduced the decline relative to sham by 2.50 and 3.15 mm on average, with positive differences in all 20 blocks for each shift. The capped rule selected the latest label in 94% and 92% of queries. It changes the inputs and errors used for learning along with age, so these comparisons cannot attribute the decline to age alone.
