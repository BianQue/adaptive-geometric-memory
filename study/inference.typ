#import "paper_style.typ": *
#let title = "Does Online Adaptation Actually Help? Isolating the Value of Parameter Updates in Closed-Loop Planning"
#set document(title:title,author:"Research draft")
#show: body => paper(title,body)

*Abstract.* A controller can benefit from fitting a model after a change even when the same update would have helped without the change. We branch from identical histories, freeze parameters while preserving state estimation, and repeat under unchanged dynamics. In simulated payload transfer, a predictor beat constant velocity but further fitting did not reliably beat freezing. In pursuit, absolute and proportional gains ranked two shifts differently. Across 20 independent fits, similarity retrieval lost ground to the latest example after both full shifts in every training block. Restricting retrieval to 12 mature examples attenuated the decline. A milder slowdown did not reproduce it. In a separate neural estimator, small gains repeated across eight fits but failed to transfer consistently to four recorded depth signals. These comparisons identify the value of specified updates at a known intervention time.

#image("volume_results/update_effect.svg",width:96%)
#caption[*Figure 1. Different comparisons can give different answers.* In two assignments of shelf speeds, the whole-policy contrast uses one set of layouts. The second and third comparisons share a different cohort, changing only the permission to fit after handover and then subtracting the unchanged-world effect. Intervals resample paired layouts.]

= Three questions behind a performance gain

A robot may reach a shelf because of its motion prior, because of its earlier approach, or because it learned from new samples. Complete policies can differ along all three paths. Even holding their history fixed leaves a further question. Would updating have helped just as much without the shift?

We first measure the contribution of further fitting. We then ask how that contribution varies with dynamics. Finally we hold the number of updates fixed and intervene on which observation supplies the next label. The last comparison can favor the latest label even when historical retrieval beats freezing.

#pagebreak()
= A paired intervention on model updates

For a task draw $i$, world $r$ and fixed driver through step $S$, let $Y$ denote placement by the horizon or negative mean separation. Define
$ D_i(r) = Y_i(r,"continue") - Y_i(r,"freeze"), quad Delta_i(r) = D_i(r) - D_i(0). $
Here 0 means unchanged dynamics. Replay the same exogenous innovations across worlds. Copy the plant, last command, predictor, sufficient statistics and buffer through $S$. Disable only the specified parameter changes from $S+1$ in the frozen arm. Both arms still receive observations, advance lags or hidden states and replan. Retain early terminal outcomes, including those before the split. Evaluate each arm on its own subsequent path. A comparison against recent examples substitutes that updater for freezing.

$D$ is the total effect of permission to fit after the common history. $Delta$ is an interaction on a chosen scale. It includes any change in excitation, observability, actuator saturation or opportunity to improve. It is not the part caused exclusively by learning new dynamics. The experimenter schedules the split. Detecting an unannounced change is a separate problem.

== How the controls differ

#data(([Comparison], [Prefix], [Freeze], [Sham], [Refits], [Scales]),
[Source vs Tent [10]],[Start],[Source],[·],[·],[·],
[Feedforward study [3]],[Prior],[Source],[·],[·],[·],
[Real-time stream [14]],[Stream],[·],[·],[·],[·],
[Payload intervention],[Yes],[Yes],[Yes],[·],[·],
[Pursuit, neural update],[Yes],[Yes],[Yes],[8],[Yes],
[Pursuit, retrieval],[Yes],[Yes],[Yes],[20],[mm])
#caption[*Scope of selected contrasts, not a priority claim.* Prefix means an identical fitted and physical history at a later intervention. Start, prior and stream denote a source model, an initial predictor or a common input order. Source denotes a non-adapted baseline. Sham means a paired unchanged-world update contrast. Refits count independent training and test blocks; scales compare proportional and absolute interactions. A dot marks a control not established by the cited comparison. It makes no claim about every experiment in that paper. The neural scale analysis used the initial cohort, separately from the eight refits. The no-adaptation baseline in [3] is distinct from freezing a previously updated model at the switch.]

Tent [10, §4] separates source prediction, normalization and parameter updates. Feedforward compensation [3, App. C.4 and D.3] changes which past example supplies supervision. Stream evaluation [14, §3; 15] charges for computational delay. We instead compare decisions after an identical approach, with and without an environmental intervention. Both rules take one gradient step. Retrieving an example takes additional work. The supplement gives implementation details, original comparisons and the complete study index.

#pagebreak()
= A better approach can precede the change

A Cartesian gantry crosses two moving shelves in a 28 × 20 × 12 grid. It observes a local occupancy cube of radius eight, moves one axial cell or waits and expands the payload at pickup. A common planner predicts free cells up to 60 steps ahead, checks both endpoints against each obstacle update, and replans after each move. Contact ends the episode. The goal is placement within 100 ticks. The supplement specifies the shelf geometry, priors and tie rules.

The last unchanged tick is drawn uniformly from 11 to 30. In A the shelves' rates are multiplied by independent draws from 1.2–1.9 and 0.45–0.85. B exchanges the factors. The predictor receives no clock schedule. It infers shelf centres from visible occupied and free rows and fits a discounted two-lag regression on consecutive observations. The sham keeps both rates unchanged.

On 48 layouts per assignment, the autoregressive policy placed 11 versus two loads for constant velocity in A, seven versus one in B. Yet in each assignment it first chose a different action by the last unchanged tick on 43 of 48 layouts. A later difference in vantage point or in access to the second shelf can already be a consequence of the pre-change policy.

== Freezing coefficients after a common history

We assigned 48 fresh layouts to A, B and a no-change control with identical sampled switch times. Every policy used the same discounted fit through $S$. At $S+1$ one continued, one froze its sufficient statistics and one changed the discount to one without discarding the initial fit. All still received fresh local views, estimated current centres, updated the two lag inputs and planned again. The frozen arm also froze whether any coefficient fit was available. The experimental intervention knows $S$; an ordinary continuing learner does not require that knowledge. This is not a change detector.

#data(([World],[Post-switch rule],[Placed],[Contact],[Timeout],[Actions diverged]),
[Sham],[Continue],[19],[27],[2],[—],
[Sham],[Freeze],[17],[31],[0],[31],
[Sham],[Cumulative],[21],[27],[0],[26],
[A],[Continue],[12],[31],[5],[—],
[A],[Freeze],[14],[32],[2],[36],
[A],[Cumulative],[13],[33],[2],[27],
[B],[Continue],[11],[34],[3],[—],
[B],[Freeze],[17],[28],[3],[38],
[B],[Cumulative],[15],[30],[3],[31])
#caption[*Effect of further coefficient updates.* Each row retains all 48 layouts. The last column counts layouts with any different action relative to continuing. The numbers reaching a decision at the intervention were 41, 41 and 42 for sham, A and B. Forecast digests diverged on all eligible layouts in each comparison.]

Continued minus frozen placement was +4.17 points in the sham (−6.25 to 14.58), −4.17 in A (−12.50 to 4.17) and −12.50 in B (−25.00 to 0). The latter had two wins and eight losses. Subtracting the sham contrast on the same layouts gave −8.33 points (−22.92 to 4.17) and −16.67 (−35.42 to 2.08). The primary required strictly positive lower bounds on both raw and sham-adjusted gains in both worlds and no more observed contacts. It failed. In B continued fitting also recorded six more contacts. The intervals do not establish a universal benefit of freezing.

#pagebreak()
#include "v35.typ"

#pagebreak()
#include "v37.typ"

#pagebreak()
#include "attribution.typ"

#pagebreak()
#include "v50.typ"

#pagebreak()
#include "depth_transfer.typ"

#pagebreak()
= What can a frozen control identify?

== Experimental choices and precedents

*State and parameters.* Recursive identification depends on excitation [7]. A residual reset is a simple alternative to maintaining a posterior on run length [8]. In meta-reinforcement learning, a recurrent state can implement rapid learning even with fixed weights [9]. OCCAM [4] and dynamics adaptation [5, 6] use prior experience to adapt controllers or models. Freezing a readout while updating the hidden state therefore answers a narrower question than disabling adaptation. In the gantry, later observations depend on each controller's own actions. In pursuit, target measurements are exogenous but the cart follows its own feedback path.

*History and stream order.* Tent [10] adapts normalization on test inputs. TTAB [11] shows how model choice and online dependence can alter comparisons. WILDS [12] evaluates generalization across natural distributions. Continual learning studies [13, 14] consider the stream and the time available to update. We control the complete prefix and evaluate task outcomes under paired dynamics. We assume time for each selected update, an assumption relaxed in time-constrained evaluation [15]. The replay comparison controls the number of gradient steps, not the expense of retrieving an example.

*What is new here?* Neither freezing nor subtracting a control is a new statistical operation. In these tasks the choice of comparator changes the interpretation: successful updating can coexist with inferior sample selection. The scale, sampling rule and training draw should therefore accompany a claim about adaptation. A regime can change how informative measurements are, how often actuators saturate, or how much error there is to remove. An interaction alone does not identify which channel changed. The controlled worlds do not establish generalization to physical disturbances or an unknown onset. We make no priority claim for the individual controls.

== References
#set text(size:8.3pt)
#ref(1)[Phillips M., Likhachev M. SIPP: Safe Interval Path Planning for Dynamic Environments. ICRA (2011).]
#ref(2)[Finean M. N., Merkt W., Havoutis I. Predicted Composite Signed-Distance Fields for Real-Time Motion Planning in Dynamic Environments. arXiv:2008.00969.]
#ref(3)[Abuduweili A., Liu C. Online Model Adaptation with Feedforward Compensation. CoRL, PMLR 229, 3687–3709 (2023).]
#ref(4)[Sanghvi H., Folk S., Taylor C. J. OCCAM: Online Continuous Controller Adaptation with Meta-Learned Models. arXiv:2406.17620.]
#ref(5)[Nagabandi A. et al. Learning to Adapt in Dynamic, Real-World Environments Through Meta-Reinforcement Learning. arXiv:1803.11347.]
#ref(6)[Levy J. et al. Meta-Learning Online Dynamics Model Adaptation in Off-Road Autonomous Driving. RSS (2025). doi:10.15607/RSS.2025.XXI.139.]
#ref(7)[Goel A., Bruce A. L., Bernstein D. S. Recursive Least Squares with Variable-Direction Forgetting. arXiv:2003.03523.]
#ref(8)[Adams R. P., MacKay D. J. C. Bayesian Online Changepoint Detection. arXiv:0710.3742.]

#ref(9)[Duan Y. et al. RL²: Fast Reinforcement Learning via Slow Reinforcement Learning. arXiv:1611.02779.]
#ref(10)[Wang D. et al. Tent: Fully Test-Time Adaptation by Entropy Minimization. ICLR (2021).]
#ref(11)[Zhao H. et al. On Pitfalls of Test-Time Adaptation. ICML (2023).]
#ref(12)[Koh P. W. et al. WILDS: A Benchmark of in-the-Wild Distribution Shifts. ICML (2021).]
#ref(13)[Cai Z. et al. Online Continual Learning with Natural Distribution Shifts: An Empirical Study with Visual Data. ICCV (2021).]
#ref(14)[Ghunaim Y. et al. Real-Time Evaluation in Online Continual Learning: A New Hope. CVPR (2023).]
#ref(15)[Alfarra M. et al. Evaluation of Test-Time Adaptation Under Computational Time Constraints. ICML (2024).]

#ref(16)[Sturm J. et al. A benchmark for the evaluation of RGB-D SLAM systems. IROS (2012). doi:10.1109/IROS.2012.6385773.]
