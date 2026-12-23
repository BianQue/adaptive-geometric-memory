#import "paper_style.typ": *
#let title = "Supplement to Does Online Adaptation Actually Help?"
#set document(title:title,author:"Research draft")
#show: body => paper(title,body)

The main article isolates the contribution of updates. These earlier controls check whether a model was supplied the correct future schedule, how much can be recovered with local views and how evaluation choices affect interpretation. Numbered references follow the article.


== Holding the physical world fixed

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
= Study index and verification

The forecast library and intervention on supplied schedules are V21–25. V26 is the two-world certificate. V27 compares whole policies, V33 freezes the original autoregression, and V35 interposes a common driver before candidate takeover. V37 is the separate pursuit plant. V41 reuses its trajectories for the exploratory change of scale. V44 is the single neural training draw; V46 is the eight-block refit. V47 is the first retrieval comparison. V49 is the exogenous depth probe and V50 the independent retrieval replication. The earlier trajectory and sampling investigations remain in the archive.

== Practical thresholds in the eight-block experiment

#data(([Tolerance], [Sham], [Slow], [Fast], [Slow wins], [Fast wins]),
[50 mm],[+0.66],[+2.96],[+0.46],[8/8],[7/8],
[100 mm],[+0.82],[+2.63],[+0.87],[8/8],[8/8],
[200 mm],[−0.06],[+0.31],[+0.62],[8/8],[8/8])
#caption[*Frozen minus continued exceedance rate in percentage points.* Each regime comprises eight blocks of 32 paired targets, 128 scored ticks per target. Ticks are repeated measurements. The threshold sweep was retrospective. A reduction in the frequency of large errors is compatible with an increase in mean error, as in sham at 100 mm.]

== Reconstructing the retrieval experiment

For each of 20 training blocks, the first test stream in every regime was checked against the upstream buffer and a separate restricted buffer. The maximum forecast difference against scalar execution was below 0.000001 m. The independent reconstruction checked 25,600 trajectories and 1,977,600 selection events, counting shared prefix decisions once per stream and regime. One float32 choice differed from the double-precision distance minimum by less than $2 times 10^(-9)$ in Euclidean distance (seed 510938, tick 72). The upstream code reproduced that choice. Maximum trajectory loss disagreement was 0.00711 mm against the prespecified 0.02 mm tolerance. The released records separate training draws, test streams and query indices.

The two full-shift declines were primary. Thirteen directional sign tests formed one family. The interval for the mean does not test sign probability. For example, the unchanged-world mean favored retrieval, but six blocks went the other way. Confirmatory language refers to the local sequence lock, not an externally registered study. The sensor analysis and threshold summaries cannot rescue a failed comparison.
