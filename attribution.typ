#import "paper_style.typ": data, caption
= Which shift makes updating more valuable?

Suppose the frozen and continued mean errors in regime $r$ are $F_r$ and $C_r$. Write $p_r=(F_r-C_r)/F_r$ when $F_r>0$, with subscript 0 for sham. The absolute interaction satisfies
$ (F_r-C_r)-(F_0-C_0) = F_r (p_r-p_0) + p_0 (F_r-F_0). $
Even if the fractional benefit is constant, the absolute interaction can grow when baseline error grows. Both units can be useful: a tracking tolerance is usually absolute, whereas comparisons across tasks may concern proportional improvement. This identity is descriptive, not an adjustment for confounding.

== A reversal on the same trajectories

We reanalysed the 64 pursuit seeds. The frozen reservoir's mean error was 290.1 mm in sham, 147.1 mm in slow and 391.9 mm in fast pursuit. At the sham fraction of 19.1%, the difference in baseline errors alone contributes −27.3 and +19.5 mm to the two interactions. The other terms contribute +32.1 and +13.5 mm. Thus slow pursuit has the larger *fractional* benefit even though fast pursuit has the larger gain in millimetres.

#image("volume_results/scale_effect.svg",width:100%)
#caption[*Figure 2. Changing the denominator changes the ordering.* Interactions subtract sham on the same seeds. Bars are marginal 95% percentile intervals from 10,000 resamples of complete seed triplets. These exploratory bootstrap intervals do not replace the locked Student bounds in the original pursuit comparison.]

The direct reductions were 19.1%, 40.9% and 22.6% of frozen mean error. Averaging each seed's percentage instead gave 10.7%, 31.5% and 17.6%. The absolute interactions divided by the sample standard deviation of each paired difference were 0.03 and 0.49. Neither standardization eliminates the dependence on regime.

== How much baseline overlap is there?

Match shifted and sham frozen errors across seeds without replacement within 10 mm, first maximizing matches and then minimizing absolute distance. Only 34 of 64 per side matched for each shift. Mean distances were 2.8 and 3.6 mm. Frozen means were 205.1 versus 206.0 mm in slow and 342.2 versus 341.9 mm in fast pursuit. Matched gains minus sham were +66.4 and −24.7 mm. This selection uses an outcome affected by the regime that also enters the difference. It breaks the original pairing and changes the population. The reversal is a warning about support, not a causal estimate at fixed difficulty.

#pagebreak()
= Does the protocol detect a repeatable benefit?

We used a public nonlinear recursive least-squares optimizer on 96 fresh pursuit seeds. The network takes the last eight measured positions through eight tanh units to predict position four steps ahead. We trained all 81 parameters on 16 separate nominal series for 300 full-batch Adam updates at 0.01. Every test trajectory starts from the same prior and fresh covariance. A measurement at tick $t$ labels the input ending at $t-4$. The first update is at 11. No update receives a future measurement or a regime label.

The solver is `NRLS_stable` from the code released with [3], with initial covariance 0.01, noise increment 0.00001, forgetting parameter 0.995 and step multiplier 0.25. We update each parameter tensor with its own covariance. This tests a component of that release. The next experiment tests its sample selection mechanism. The two tasks use our own simulator and predictor.

#data(([Regime], [Frozen], [Continued], [Gain (95% interval)], [Relative], [Paired $d_z$]),
[Sham],[250.57],[252.16],[−1.60 (−3.12, −0.04)],[−0.64%],[−0.21],
[Slow],[67.00],[64.88],[2.12 (1.54, 2.74)],[3.17%],[0.69],
[Fast],[395.09],[390.57],[4.52 (2.50, 6.65)],[1.14%],[0.43])
#caption[*Separation and gains in mm.* The 128 scored actions start at tick 64. Both carts update their eight readings and follow their own feedback. Only one continues to update the weights. Forecasts are clipped at ±1.5 m.]

The interactions were 3.72 mm (2.00 to 5.44) and 6.12 mm (3.98 to 8.33). Updating hurt in sham, so these exceed the direct gains. The four one-sided lower bounds were 1.46 and 2.18 mm directly, 1.74 and 3.70 mm after subtraction. Each uses the 0.0125 quantile of 10,000 paired bootstrap draws. All four also cleared zero on the prespecified relative scale. Only 10 slow and 52 fast cases matched sham within 10 mm. Claims about equal baseline difficulty remain weak.

== Repeating training changes the unit of inference

We repeated the whole procedure with eight independent network initializations, each with 16 new training series and 32 new test targets. Mean improvements were 3.94 mm (block range 2.61–4.96) and 4.10 mm (2.62–5.82). Mean sham was −1.04 mm. The mean interactions were 4.98 and 5.13 mm. Every block was positive on all four shifted comparisons. Each one-sided exact sign test gave $1/256$ against probability one half, below $0.05/4$. This tests repeatability across training and test draws within this design. It neither establishes an engineering threshold nor measures variation across architectures.


== How large is the benefit at a tolerance?

A retrospective check counted ticks strictly outside illustrative tolerances of 50, 100 and 200 mm. At 100 mm, exceedance fell from 21.28% to 18.65% in slow pursuit and from 73.69% to 72.81% in fast pursuit. Both improved in all eight blocks. For a 5 mm minimum mean gain, however, zero slow and two fast blocks qualified. At 2 mm every block qualified in both regimes; at 10 mm none did. These are sensitivity thresholds, not specifications supplied by an operator. We treated the block as the independent unit throughout.

#pagebreak()
= Which observation should drive the next update?

We port the feedforward compensation rule of Abuduweili and Liu [3] to 96 new pursuit seeds. We call the authors' released replay buffer, using its feature similarity, single nearest input and stochastic gradient update. We change the task, predictor and timing of label admission. Algorithm 2 of [3] queries the buffer before appending the current data. We admit a newly matured pair before querying, so the most recent label is eligible. We do not use their stationarity test or uncertainty estimates. Abrupt switches lie outside the slow-variation motivation of [3]. This tests a selection rule under different conditions.

== One change to the training data

Use the same network architecture with a new nominal training set and initialization. Store an eight-reading vector only once the measurement four steps later arrives. Query with the latest eight readings, ranking all eligible vectors by inverse one plus root mean squared distance. The selected pair drives one squared-error gradient step at 0.001 before forecasting. At tick 64 compare three branches from the identical fitted state. Continue similarity retrieval, freeze weights, or update once using the latest matured example. No branch changes the exogenous target. A separate reconstruction checked all 52,128 choices from raw readings and replayed the three controllers, including sensor noise and clipping.

#data(([Gain over], [Sham], [Slow], [Fast], [Slow less sham], [Fast less sham]),
[Freeze],[0.30],[1.60],[1.53],[1.30],[1.23],
[Recent],[3.12],[−1.42],[−2.48],[−4.53],[−5.60])
#caption[*Reduction in mean separation from similarity replay, mm.* The first row tests further updating with this rule. The second holds the number of updates fixed and changes the source of supervision. Neither row passed the same four-bound criterion, applied separately per comparator.]

Relative to freezing, slow pursuit improved by 1.60 mm (95% interval 0.57 to 2.66). Its interaction was 1.30 mm (−0.50 to 2.90). In fast pursuit, direct and interaction intervals both included zero. Compared with recent examples, retrieval's advantage in sham became a disadvantage in the shifted point estimates. Interactions were −4.53 mm (−7.06 to −1.84) and −5.60 mm (−8.47 to −2.74). These intervals describe one training draw.

== What the buffer contained

Of 12,288 queries per regime after handover, the chosen label predated the switch in 5,293 sham, 4,619 slow and 5,344 fast decisions. Median label ages were 49, 41 and 49 steps. The most recent label won only 2,501, 3,335 and 2,199 times. Older examples may be informative or misleading. Age alone cannot explain the contrast because the selected examples also differ in inputs and residuals. Comparing the two optimizers across studies cannot identify the better optimizer: the prior, data, updates and test seeds differ. The valid comparison changes one choice within each experiment.
