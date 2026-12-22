#import "paper_style.typ": *
#let title = "Learning Motion or Recognizing a Schedule? Paired Interventions in Dynamic Planning"
#set document(title:title,author:"Research draft")
#show: body => paper(title,body)

*Abstract.* A controller can benefit from a forecast without learning how motion changed. We separate access to a correct schedule, selection among two supplied schedules and online coefficient updates. In a discrete payload transfer task, a correct message raised placements from 8 to 26 of 48; the same message under unchanged motion reduced placements from 33 to 18. Choosing between two known schedules reproduced the benefit for a specified switch but failed on unseen rates. Without supplied clocks, discounted autoregression beat constant velocity in two new conditions. Yet after aligning histories through the switch, continued fitting placed 12 versus 14 and 11 versus 17 of 48 compared with freezing coefficients. These experiments support an effect of prior information and fail to establish a benefit of updating after the change. A separate depth replay shows why bounding the age of observations need not minimize reconstruction loss.

#image("volume_results/update_effect.svg",width:98%)
#caption[*Figure 1. Different interventions answer different questions.* A assigns the faster rate to the first shelf, B to the second. The first pair compares whole policies in V27. The next pair changes only fitting after a common prefix in V33. The final pair subtracts the V33 no-change contrast. Intervals resample paired layouts.]

= The ambiguity of an apparent adaptation gain

Consider two policies trained from local observations. One places more loads after an unexpected speed change. Three explanations remain: better actions before the change, a useful motion prior, or better adaptation to new observations. The first alters which obstructions the controller will see. The second can help even when no model parameter is updated after the shock. A comparison between complete policies cannot isolate the third.

We use interventions on the forecast within a fixed world, and then intervene on the update rule after a shared physical and observational history. The main experimental outcome is placement by a finite horizon. Contacts and timeouts remain separate. A second analysis asks what feedback could achieve if the controller knew exactly which two worlds were possible. No experiment assumes that an unobserved future is available to an ordinary controller.

#pagebreak()
= Holding the physical world fixed

== Task and planner

A Cartesian gantry occupies one cell in a 28 × 20 × 12 lattice. Reaching the pickup expands the load to include its six axial neighbours. Two full-height shelves, five columns by nine rows, slide along the row axis. Their centre columns are 8 and 19. A temporary obstruction can close the entire cross-section at column 4, 5 or 6. Each shelf centre follows a rounded sinusoid with amplitude 3–5 cells, period 11–23 ticks and random phase. The obstruction, when present, starts at tick 2–5 and lasts 6–18 ticks. Each tick obstacles move first. The controller receives a clipped occupancy cube of radius eight, moves by one axial step or waits, and checks occupancy again, with forced expansion at pickup. Contact ends the run; otherwise the objective is placement within 100 ticks. This is discrete planning without force or grasp dynamics.

Dynamic planners can represent safe intervals [1] or predict future distance fields [2]. Here a common planner uses time-indexed occupancy. Let $F_t$ be the predicted free set accounting for load and boundaries. A reachable set $R$ advances to $F_t inter N[R inter F_t]$, with waiting in the closed neighbourhood. This checks both endpoints against the obstacle update. At the earliest reachable target, backtrack valid predecessors and take the smallest legal first index. If unreachable, wait. Each call treats pickup or placement as its current target, not a joint optimization. We replan for up to 60 steps or the remaining horizon. Separate forward propagation checks arrival time and first action.

== The role of prior information

The original predictor minimizes accumulated visible row disagreements over a sinusoidal library of three amplitudes, thirteen periods and 48 phases per shelf. It copies present visible occupancy and propagates fitted bands; current outside-band cells and column 6 are held. The latter can retain a shelf fragment. No unseen band is predicted until observed. In V21, 64 layouts each had an open and a delayed-obstruction condition. Reactive window backoff and fixed 16 frames both placed 21/128, with 83 versus 39 contacts. In a secondary contrast the model forecast placed 102/128 against 46 for a single-frame fit and 17 for a static fit. The single view cannot generally identify velocity.

In V22 the fitted model placed 38 of 48 with its expected clock, 23 with random clock increments and eight when one shelf sped up and the other slowed down. Under sustained change, contacts rose from two to 39. A different world can also be harder. We therefore changed a controller’s belief *within* each physical movie.

#data(([V23 world],[Message],[Placed],[Contact],[Timeout]),
[Unchanged],[Ordinary],[33],[5],[10],
[Unchanged],[Notice],[18],[21],[9],
[Changed],[Ordinary],[8],[37],[3],
[Changed],[Notice],[26],[5],[17])
#caption[*Table 1. The same message can help or harm.* Forty-eight paired layouts. Notice at tick 19 supplies rates 1.6 and 0.6 after tick 18. It is false in the unchanged world. The two arms agree through tick 18.]

#pagebreak()
= What changes when the correct model is missing?

Notice improved placement by 37.50 percentage points (95% paired interval 22.92 to 52.08) under the specified change. It reduced placement by 31.25 points (−45.83 to −16.67) without that change. The paired interaction was 68.75 points (47.86 to 89.58). An advance announcement gave 28 and 17 placements, respectively, but changed planning before tick 19. Notice identifies the total effect of supplying a belief. Later views depend on decisions and can differ across arms.

== A selector with two candidate clocks

V24 lets the controller compare ordinary and changed clocks using the sum of the two shelves’ minimum accumulated losses. Ties retain the ordinary model; later decisions can reverse. Both candidates know the possible switch tick, rate pair and shelf assignment. On 48 new changed layouts, selection raised placements from 10 to 28. Contacts fell from 35 to two while timeouts rose from three to 18. The selector matched notice actions throughout, although only 30 of 47 eligible runs chose change at tick 19. One run ended before choosing. Two of 48 matched controls selected change transiently. An exploratory first-shelf selector with both shelves still used for prediction placed 27, so the necessity of joint selection is unresolved.

#data(([V25 world],[Ordinary],[Selector],[Contacts],[Timeouts],[Feasible]),
[Unchanged],[37],[37],[3 / 3],[8 / 8],[48],
[Specified],[7],[24],[36 / 3],[5 / 21],[44],
[Unseen A],[15],[13],[26 / 24],[7 / 11],[43],
[Unseen B],[17],[17],[26 / 26],[5 / 5],[46])
#caption[*Table 2. Frozen library, new physical schedules.* First two numeric columns are placements. Paired entries give ordinary / selector. Feasibility uses the whole future and both task stages. Each row includes 48 layouts.]

For unseen motion, the last unchanged tick $S$ is uniform on integers 11 through 30. Relative rates are drawn uniformly from 1.2–1.9 and 0.45–0.85, assigned in that order for A and swapped for B. Shelf $j$ advances on phase time $min(t,S)+r_j max(0,t-S)$. The controller is not told the realized parameters. Selection beat ordinary by 35.42 points (18.75 to 50.00) in the specified condition. It lost 4.17 points in A (−16.67 to 8.33); no terminal category differed in B. The latter is not evidence of population equivalence. In V25 nine matched runs selected change transiently. In A, 42 selected the alternative at least once, 37 diverged from ordinary in action and 17 changed terminal category. In B these totals were 12, five and zero. The primary transfer test failed.

== What these failures rule out

The ability to choose the correct member of a closed library does not identify motion outside that library. Conversely, the high feasibility counts do not imply that the relevant trajectories can be learned from the available observations. The next experiment withholds the clocks while preserving the geometry, task and viewpoint rules.

#pagebreak()
= Learning without a clock library

== Online estimator

V27 uses 48 new layouts under A and B. For each observed band, compare candidate centres 5 through 15 with visible occupied and free rows at the centre column. Minimize disagreement, then distance from the previous estimate (initially 10), then centre index. Let $z_t$ be the chosen centre minus ten. On observing three consecutive centres, form $x_t=(z_(t-1),z_(t-2))^T$ and update
$ G <- lambda G + x_t x_t^T, quad h <- lambda h + x_t z_t, quad beta=(G+0.2 I)^(-1)h. $
Start with zeros. Discount is 0.85 per eligible update or one in the cumulative arm. Gaps interrupt training but retain fitted statistics. Forecast recursively using the last two offsets, duplicating the latest if a lag is missing. Hold until fitted. Clip recursive offsets to [−5,5] and round predicted centres for occupancy. No motion frequencies, switch or candidate trajectories are given to these learners. Band geometry, axis, width, permissible centre range, current crop and obstacles outside the bands remain strong priors.

#data(([Method],[A placed],[A contact],[A timeout],[B placed],[B contact],[B timeout]),
[Hold centre],[2],[46],[0],[1],[47],[0],
[Velocity],[2],[46],[0],[1],[46],[1],
[Discounted AR],[11],[33],[4],[7],[39],[2],
[Cumulative AR],[9],[34],[5],[13],[31],[4],
[Two clocks],[9],[31],[8],[13],[26],[9],
[True future],[44],[0],[4],[40],[0],[8])
#caption[*Table 3. Six controllers on the same 48 layouts per assignment.* Velocity extrapolates the last consecutive displacement. The two-clock library retains its original priors. True future supplies exact occupancy to the same planning horizon and is privileged.]

Compared with velocity, discounted fitting increased placements by 18.75 points (6.25 to 31.25) in A and 12.50 (4.17 to 22.92) in B, with fewer observed contacts. Against hold, intervals were 6.25 to 31.25 and 2.08 to 22.92. The specified comparison against the two simple controls passed. Yet cumulative fitting and the two-clock selector each placed 13 loads in B, with fewer contacts than discounted fitting. Full-future placements matched the separate feasibility counts here, without implying that the receding-horizon planner is optimal generally.

== The wrong counterfactual for adaptation

On each assignment, the first action divergence from hold occurred by the last unchanged tick on 38 of 48 layouts, and from velocity on 43. A different approach trajectory can change both the geometry at pickup and opportunities to observe the second shelf. Even a clean result against velocity therefore cannot establish that fitting *after* a change improved the outcome. We designed a separate intervention to preserve the entire pre-change trajectory.

#pagebreak()
= Freezing coefficients after a common history

In V33 we assigned 48 fresh layouts to A, B and a no-change control with identical sampled switch times. Every policy used the same discounted fit through $S$. At $S+1$ one continued, one froze its sufficient statistics and one changed the discount to one without discarding the initial fit. All still received fresh local views, estimated current centres, updated the two lag inputs and planned again. The frozen arm also froze whether any coefficient fit was available. The experimental intervention knows $S$; an ordinary continuing learner does not require that knowledge. This is not a change detector.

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
#caption[*Table 4. Effect of further coefficient updates.* Each row retains all 48 layouts. The last column counts layouts with any different action relative to continuing. The numbers reaching a decision at the intervention were 41, 41 and 42 for sham, A and B. Forecast digests diverged on all eligible layouts in each comparison.]

Continued minus frozen placement was +4.17 points in the sham (−6.25 to 14.58), −4.17 in A (−12.50 to 4.17) and −12.50 in B (−25.00 to 0). The latter had two wins and eight losses. Subtracting the sham contrast on the same layouts gave −8.33 points (−22.92 to 4.17) and −16.67 (−35.42 to 2.08). The primary required strictly positive lower bounds on both raw and sham-adjusted gains in both worlds and no more observed contacts. It failed. In B continued fitting also recorded six more contacts. The intervals do not establish a universal benefit of freezing.

== Why outcomes, not prediction counts, matter

A changed digest means that the future mask presented to planning changed somewhere. It need not change any reachable state before the horizon. Conversely, a changed action can redirect future sensing. We therefore retain every early terminal event and compare assigned policies, rather than conditioning on divergent predictions. The strongest result is the separation between a whole-policy advantage over weak predictors and failure to show an advantage from further updating after the switch.

#pagebreak()
= Could a local observer ever succeed?

V26 asks a different question on V25 layouts. Suppose the controller knows both complete occupancy movies and their timing, but not which movie is real. What observation radius suffices to guarantee placement in both? This assumption is substantially stronger than giving a learner the shelf geometry.

== A finite-horizon certificate

Let $W_t^i$ be the set of states winning with branch $i$ disclosed, and $J_t$ those winning both with local observation. States include position and load. Compute the informed sets by backward reachability. An action must survive the current obstacle update and arrival occupancy, including mandatory load expansion. Placement while loaded succeeds immediately. No unfinished state wins at the horizon.

At a revealing state, the two predicted local observations differ. The controller can then identify the branch, so the joint winning set equals the intersection of the two informed sets at that state. At an unrevealing state require a common legal action leading to immediate success or a jointly winning successor. The next physical state is identical given this action and survival. Backward induction proves necessity because identical histories admit no different choice before revelation, and sufficiency by concatenating common actions and the two informed continuations. Without sensing, the common-action rule applies at every state.

#data(([Possible worlds],[Blind],[Radius 1],[Radius 2],[Radius 4],[Radius 8],[Informed]),
[Original / specified],[44],[44],[44],[44],[44],[44],
[A / B],[39],[41],[41],[41],[41],[41])
#caption[*Table 5. Guaranteed placements among 48 pairs in each row.* Informed means each world is individually feasible. A forward search independently checked the existence of a reachable revealing state with viable continuations. Radius zero matched blind.]

All 44 jointly feasible specified pairs admitted a common trajectory. In A / B, 39 of 41 did; the two remaining pairs needed feedback, and a one-cell neighbourhood sufficed. These numbers provide an upper benchmark under a two-world prior. They do not prove a learner could distinguish all possible rates from one local view. In particular, the gap between 39 common paths and the observed placements is not a measure of the value of feedback for a learner with unknown schedules.

== Statistical scope

The V21 open and delayed runs share 64 layouts. V22–25, V27 and V33 each use disjoint blocks of 48 layouts from one generator. V26 reuses V25. We use paired percentile intervals over 10,000 layout resamples, carrying each layout’s worlds together for interactions. The V27 and V33 seeds for resampling are 271828 and 331007. Protocols were committed sequentially after earlier findings. These intervals do not control the error rate across this research sequence. Forecast digests check replay identity, not model accuracy. Human authorship and independent external replication remain open.

#pagebreak()
= Supplement: observation age in recorded depth

A separate experiment tests whether a feedback rule that chooses *what to observe* can maintain a depth image. It is not a validation of gantry dynamics. SampleDepth [3] predicts sampling masks for depth completion. We instead use latest observed values, without a completion network, and test starvation under a simple budget. Age bounds [4] concern freshness, not reconstruction accuracy.

V28 initialized all 192 tiles, each 40 × 40 pixels, then requested 24 distinct tiles before seeing the next frame. The policy receives only these samples. A separate scorer sees the whole frame. Valid depth incurs absolute error capped at 500 mm and divided by 500; a validity mismatch costs one, two missing values zero. A ridge fit predicts tile loss from age, innovation per elapsed frame, neighbour innovation, missing fraction and an age interaction using revealed residuals and discount 0.95. The baseline cycles in row order. Oldest-first ties make it identical to cycling. Each TUM movie [5] contributes 160 frames; eight Washington scenes [6] contribute 96 each. These are prerecorded views, not action-dependent sensor trajectories.

#data(([Recording],[V28 cycle],[Greedy],[V31 cycle],[Greedy],[Guard],[Lottery]),
[Walking static],[.11011],[.11990],[.11075],[.11095],[.10558],[.11922],
[Walking xyz],[.16558],[.16570],[.19167],[.16777],[.17910],[.20524],
[Sitting static],[.09482],[.10546],[.09387],[.09962],[.09385],[.10299],
[Sitting xyz],[.09737],[.29665],[.12335],[.12304],[.11979],[.13520])
#caption[*Table S1. Mean normalized loss, lower is better.* V28 used frames 0–159; V31 reset at frame 160 and used frames 160–319 of the same recordings. Lottery replaces the learned remainder by random sampling.]

Greedy failed the 5% gate on all four recordings. On sitting xyz, 123 of 192 tiles were never refreshed after initialization. Washington means were .252822 greedy versus .251610 cyclic, weighting each scene equally. Across 120 movie-policy combinations, a uniform 24-tile scoring sample differed from the full score by .003435 on average in absolute value (maximum .010138). It did not guide selection.

V31 reserved 12 slots for the oldest tiles. While a tile waits, each of those selected leaves the set ahead of it; at most 191 competitors can precede it. Thus maximum post-refresh age is 15. The observed maximum was 14, versus 158 for greedy and seven for cycling. No suffix arm left a tile permanently unvisited. Guard beat cycling on all four suffixes but lost to greedy on walking xyz: validity mismatches fell 0.80 points while capped valid-only error rose 19.96 mm. The joint test failed. The .000021 gain over cycling on sitting static came from missingness, despite worse valid-only error.

== References
#set text(size:8.6pt)
#ref(1)[Phillips M., Likhachev M. SIPP: Safe Interval Path Planning for Dynamic Environments. ICRA (2011).]
#ref(2)[Finean M. N., Merkt W., Havoutis I. Predicted Composite Signed-Distance Fields for Real-Time Motion Planning in Dynamic Environments. arXiv:2008.00969.]
#ref(3)[Shomer A., Avidan S. Prior based Sampling for Adaptive LiDAR. arXiv:2304.07099.]
#ref(4)[Yates R. D. et al. Age of Information: An Introduction and Survey. IEEE JSAC (2021). doi:10.1109/JSAC.2021.3065072.]
#ref(5)[Sturm J. et al. A benchmark for the evaluation of RGB-D SLAM systems. IROS (2012). doi:10.1109/IROS.2012.6385773.]
#ref(6)[Lai K., Bo L., Ren X., Fox D. A Large-Scale Hierarchical Multi-View RGB-D Object Dataset. ICRA (2011). Washington RGB-D Scenes v1.]
