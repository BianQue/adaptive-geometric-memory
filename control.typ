#import "paper_style.typ": *
#let title = "When Computation and Motion Interact: Endogenous Deadline Misses and Recovery in Robotic Mapping"
#set document(title:title,author:"Research draft")
#show: body => paper(title,body)

*Abstract.* A robot's motion changes the observations that determine its next map update. Replaying one delivery sequence can therefore omit reachable positions. We propagate sets of possible cache tags conditioned on pose and held command. In four finite cases the resulting outer bound contained every reachable state and removed 77–91% of the extra position occurrences allowed by ignoring the cache. In a moving-gate simulation, committing work after missed commands reversed the contact ordering seen with rollback. A service bound predicted recovery on 300 schedules from 75 recorded scan windows. Yet 1,565 of 3,255 delivered directions sacrificed clear distance on the fresh scan. A direct comparison on a running host found no missed deadlines in 9,600 calls. Simple local reconstruction was faster than the tested tiled methods. We characterize a possible failure mechanism and the limits of a recovery guarantee.

#image("volume_results/schedule_reversal.svg",width:95%)
#caption[*Figure 1. The same timing pattern can reverse its association with contact.* Positive means more contact under clustering. Each interval resamples paired layouts. Two separate cohorts use transform counts or imposed omissions, not elapsed processor time.]

= Where the disturbance enters

What produces a run of missed commands? Analyses of consecutive misses and recovery [1, 2] characterize the response to constrained loss sequences. Feedback scheduling already changes sampling periods using execution times and workload [3]. DMAC [11] uses the probability of miss subsequences to design a controller. We ask a narrower question. Holding the current geometric answer fixed, how does a write made on a late tick change which future commands arrive? This question matters when a robot moves while its map is being updated.

Incremental mapping systems such as Voxblox, FIESTA and nvblox [4–6] address mapping cost. We do not compare their performance. We instead intervene on the memory that records completed work, check the resulting delivery sequence, and replay that sequence with a different backend. We first ask when fixing the delivery sequence loses possible motions, then how much can be certified without listing entire caches. Finally we test whether guaranteed delivery preserves geometric quality or improves actual service.

#pagebreak()
= When motion changes the delivery schedule

A fixed sequence describes only those runs for which that sequence applies. A path perturbation can change the input to the cache. Even the set of positions generated under *every* disturbance with the nominal sequence forced can then omit a position that actually occurs. The following example gives a finite counterexample.

== A joint state for observation, computation and motion

Write $s=(x,h,K)$ for physical position, held command and committed tags. At time $t$ the view is $o=H_t(x)$ and the service rule returns updated tags and a delivery bit $(K',d)=S_t(K,o)$. Set $u=pi_t(x,o)$ on delivery and $u=h$ otherwise. With disturbance $e$ the next state is $(F_t(x,u,e),u,K')$. Take the union over current states and allowed disturbances, merging only identical triples at the same time. This recursion is exact for deterministic observation and service and a prescribed set of disturbances at each tick. Inductively every successor has a predecessor and an admissible disturbance, and every feasible history contributes a successor. For history constraints or a queue one must carry the corresponding state too.

A sufficient test for a fixed mask is to compute the reachable triples under that mask and check the service bit *before* forcing it at every reachable triple. If all bits agree, induction gives identical joint reachable sets. A failed test calls for joint propagation; it need not imply any position discrepancy.

== A witness small enough to enumerate

On a ring of 17 cells, mark cells 1, 4, 5, 9 and 13 plus $(2t+3) mod 17$. The view is nine bits at offsets −4 to 4. Start at zero with an empty cache and zero held motion. Repair mismatches from left to right, retaining partial work. Deliver only on a complete match. Move one cell right if the four right bits sum to no more than the four left bits, left otherwise. Repeat the held action on a miss. After actions 0, 4, 8 and 12 add −1, 0 or 1 to the position. The forced comparator replans from its own view on the undisturbed path's delivery ticks.

#data(([Repairs], [Changed masks / 81], [Mixed delivery], [Omitted positions], [Extra positions]),
[2],[71],[12],[10],[9],
[3],[75],[13],[14],[9],
[4],[77],[12],[11],[1])
#caption[*Exact sets after each action.* The last three columns count ticks out of 16 with both delivery outcomes, a reachable position missing from the forced set, or a forced position outside the reachable set. The latter two can coexist. A second implementation enumerated all 81 words at each capacity.]

With two repairs and disturbances −1 then +1, no update arrives through tick 6. Position is zero. The forced set at that tick contains only 1–3 and 13–16. This refutes unconditional containment, not conditional analysis given a specified sequence. The example is constructed. Its state count, sensor model and repair units do not describe the host scheduler.


== The conditional special case

When the loss sequence is imposed externally, the transition test is unnecessary. One can propagate positions and velocities under those forced decisions, allowing the controller to replan on each branch. The supplement reports such conditional tubes on recorded gate trials. They contain the observed trajectories but rarely certify a deviation below 10 cm. They do not cover an altered delivery sequence.

#pagebreak()
#include "v51.typ"

#pagebreak()
= Exact geometry, unequal work

== Observation, computation and control

Let $x_t$ include pose, velocity and the previous command; $o_t$ is the current observation and $m_t$ is the stored map. A query at $x_t$ requests a vector $q_t$. An exact backend computes the same $q_t$ whenever given the same state and observation, but its work $w_t$ depends on $m_t$. The controller proposes $u_t = pi(x_t,q_t)$. In the first experiment it issues $u_t$ if $w_t <= b_t$, otherwise repeats the last issued command. The plant advances under the issued command. The update rule decides which writes enter $m_(t+1)$ even if the proposal was withheld. Later queries, inputs and costs can therefore differ between runs.

The moving-gate plant [7] is a 1 kg sphere of radius 0.115 m on three sliding axes with damping 20 N s/m and no gravity. Four gates at 1.5, 3, 4.5 and 6 m have 1.3 m square openings. Their centres follow independent rounded sinusoids (three cells of amplitude, 0.16 radians per tick) around layout-specific offsets. Gates move first. Each 100 ms tick applies 20 N per unit command component over ten 10 ms integration steps. Runs stop at first detected contact, a forward coordinate of 6.9 m, or 95 ticks. We check contacts in the integrator and at the final state. No continuous collision or physical safety claim follows.

== What the map guarantees

The tunnel has $88 times 48 times 36$ cells of side 10 cm. At each rounded pose the planner receives the 23 transverse planes from four behind through eighteen ahead. It scores 121 forward rays with slopes in steps of 0.2 from −1 to 1 on each transverse axis. The next thirteen rounded positions yield 1,253 unique queries. Exterior transverse centres have score zero. A prefix stops below squared clearance four. The ray score is 5,000 times prefix length plus summed squared clearances capped individually at 25, minus the squared norm of the integer slope indices. The planner requests the first step of the highest scoring ray, or zero if its prefix is empty.

For occupied centres $O_i$ on plane $i$ and transverse location $u$, store
$ F_i(u)=min(36,min_(v in O_i) norm(u-v)^2), quad Q(x,u)=min_(abs(i-x)<=5)((i-x)^2+F_i(u)). $
The empty minimum is infinite. Separation of squared distances [8] is exact: the central term caps the answer at 36, so axial offsets of six or more cannot improve it. A full validator compares plane bytes. An envelope validator compares only the requested lateral range expanded by five rows. Rows beyond it cannot improve any current answer. When it skips a build, the old snapshot must remain paired with the old field until it is actually rebuilt. Overwriting that snapshot alone would hide an edit if the probe moved back.

== An intervention that preserves answers

At an edited tick we toggle one voxel per plane at height index 18, at row 1 if the rounded lateral index is at least 24 and row 46 otherwise. The far row is outside the query envelope. Each tick starts with clean occupancy. The physical world never receives the edit. A tag denotes absent, low or high; crossing the midline can change a sustained tag. We check exact answers against clean geometry at visited poses, not across trajectories that have already separated.

#pagebreak()
= When a scheduled edit becomes a missing command

*Proposition 1 (transition rule).* Assume full-plane comparisons against the preceding committed observation, forward index movement of at most one cell, and at most two changing gate planes in a window. On an unchanged tag, at most one entering plane and two gate planes need work. On a changed tag at least 22 planes overlap. Excluding at most two gates leaves 20 planes with a changed remote bit. Thus every integer budget from 3 to 19 yields the same miss sequence, exactly the tag changes, after a free initial build. Induction gives the same trajectory across these budgets under deterministic feedback. The budgets describe one equivalence class, not independent replications.

== Paired evidence

After a pilot failed, we locked the opposite prediction on 192 new layouts. Each layout received six scheduled ticks on a 60-tick circle, either consecutive or ten apart, sharing a uniform starting phase. We applied each schedule to command delivery directly or to the observation. All late work committed. Withholding above four transforms is a count intervention. Runs ending before the last scheduled tick remain in the assigned group.

#data(([Condition],[Triggers seen],[Misses],[Force changed],[Contacts]),
[No disturbance],[0],[0],[0],[14],
[Direct, clustered],[1,123],[1,123],[526],[33],
[Direct, spaced],[1,124],[1,124],[350],[16],
[Full, clustered],[1,137],[456],[129],[13],
[Full, spaced],[1,087],[2,173],[815],[31],
[Envelope, clustered],[1,136],[30],[—],[14],
[Envelope, spaced],[1,120],[2],[—],[14])
#caption[*Table 1. From scheduled edits to contact.* All rows contain 192 runs. Force change compares held and proposed force on the same tick, reconstructed from recorded poses; dashes denote unreported counts. Four clustered and 26 spaced full runs saw fewer than six triggers.]

The primary full comparison gave 19 spaced-only contacts against one clustered-only (exact two-sided paired test $p=0.0000401$). Spaced minus clustered was +9.38 percentage points (95% interval 5.21 to 14.06). Direct omission gave 22 clustered-only against five spaced-only. The exploratory difference of the two schedule contrasts was +18.23 points (11.98 to 25.00). This compares entry points, not spacing at equal realized loss. Full validation missed 215 and 1,086 times outside the scheduled ticks. The transition rule held on all 34,865 noninitial full boundaries. Under envelope validation, an edited snapshot built for another reason can still require later repair.

== Holding the delivery schedule fixed

A separate experiment (V4) replayed each of 1,440 earlier timing masks with the opposite backend, full cache or rebuild, and the same fallback. All 93,094 ticks matched in proposed and issued commands, distance digests, position, velocity and outcomes. This negative control removes the backend effect when delivery is imposed. It does not measure the alternate backend’s natural timing. Later commit experiments also replayed issued schedules against an unrestricted clean simulation.

#pagebreak()
= Write policy changes the failure mode

== The frontier that stops advancing

We repeated the schedules on 128 new paired layouts. Over four builds, the controller either kept all refreshed planes or restored the last committed state. Both computed a proposal before withholding it. This models transaction semantics rather than CPU preemption.

#data(([Validator and writes],[Clean],[Clustered],[Spaced],[Clustered minus spaced]),
[Full, commit],[6],[7],[18],[−8.59 (−13.28, −3.91)],
[Full, roll back],[6],[95],[8],[+67.97 (59.38, 75.78)],
[Envelope, commit],[6],[6],[6],[0],
[Envelope, roll back],[6],[17],[7],[+7.81])
#caption[*Table 2. Contacts per 128 layouts.* Last column in percentage points. The full-validator paired interaction was +76.56 points (67.19 to 85.94).]

Suppose the window width is $W$, the robot moves only forward or stays, and there is no prefetch beyond the last committed window. At displacement $d$ from that window at least $min(d,W)$ planes are new. Once $d>b$ for constant $b<W$, rollback cannot advance the frontier. The same inequality then persists by induction even after the disturbance ends. Increased service, a reversal or a successful prefetch can break this argument. In 122 clustered rollback runs the frontier crossed the threshold, none recovered, and 89 ended in contact. Conditioning on crossing is descriptive. It is the paired assignment in Table 2 that identifies the effect of changing writes.

== When the processor really stops work

The bounded scheduler made at most four transforms after initialization. Above capacity, one scheduler discarded the opportunity to build, one committed the four most forward dirty planes and one the four rearmost. None proposed a command from incomplete geometry. In 128 new layouts, clustered contact counts were 95, 40 and 65. Front service reduced contact versus discard by 42.97 points (34.38 to 51.56). With spacing, counts were 5, 12 and 15. Here front service increased contact by 5.47 points (1.56 to 10.16). Progress can displace a version needed again on the next tick.

A further test doubled capacity from one to two versions per position, at most 79,488 versus 158,976 persistent payload bytes. Exact matches promoted the latest hit; insertion evicted the least recently used version. On 128 further layouts, two versus one with front service gave 26 versus 46 clustered contacts and 5 versus 15 spaced. Under spacing, both two-version orders and discard matched over all 8,066 ticks. A single pulse leaves the clean static version available and the next two steps introduce at most two new and two gate planes. That part of the primary comparison was redundant by construction. Two versions still consumed 15,822 transforms versus 12,801 for discard. The count rule omits comparisons and memory traffic.

#pagebreak()
= A service bound with variable capacity

A useful recovery condition must refer to work that survives a miss. Let $D_i$ be the number of required invalid items before tick $i$, $0<=D_i<=W$. Delivery occurs exactly when $D_i<=b_i$. On a miss let $c_i$ count distinct current repairs that are committed ($0<=c_i<=D_i$). At the next boundary at most $A_i$ new invalid items enter or arise from edits, after accounting for usable prefetch. Invalidations of just-repaired items count as arrivals. Unrequested items can leave. Each surviving invalid item must be either residual or new. Consequently
$ D_(i+1) <= min(W, D_i-c_i+A_i). $
Committing only in-budget work gives $c_i=b_i$ on a miss; atomic rollback gives zero. A full write after overrun exceeds the in-budget cap and uses the actual $c_i=D_i$ in the same accounting. Prefetch that consumes service must be deducted before counting committed repairs. A future hit can only be credited once.

*Proposition 2 (prefix test).* Start with $U_0>=D_0$, at most $W$. For a proposed all-miss path, let $s_i$ lower-bound committed repairs on a miss and $a_i$ upper-bound arrivals. Set $U_(i+1)=min(W,U_i-s_i+a_i)$ while $U_i>b_i$. If $U_j<=b_j$, delivery occurs by tick $j$, assuming the episode continues. Conversely, in the scalar adversarial model with jointly attainable extremes, a run of $k$ misses is possible exactly when $U_j>b_j$ for every $0<=j<k$.

*Proof.* Along any surviving all-miss prefix, the right side is monotone in backlog. Replacing actual service and arrivals by their pessimistic bounds preserves $D_j<=U_j$. Conversely choose the largest allowed initial backlog, minimal repair, maximal arrivals and no disappearance except clipping at $W$. That path attains the recursion. Geometry can prevent simultaneous extremes; the necessity claim is only for the scalar model. We exhaustively checked 191,160 prefix tests for widths one to four, four ticks, budgets and arrivals zero to two, work-conserving partial service and arbitrary cancellations.

== Burst tolerance and feedback

A necessary condition to miss through index $j$ is $b_j + sum_(i<j) (s_i-a_i)<U_0$. If $b_j>=b_min$ and every surviving prefix satisfies $sum_(i<j)(s_i-a_i)>=delta j-sigma$, with $delta>0$, misses are at most $max(0,ceil((U_0-b_min+sigma)/delta))$. The condition can be verified on reachable states rather than independent arrivals. For example, under a held command, if map motion and edits add at most $a$ per tick except for a total burst of $sigma$, and each miss commits at least $s>a$, then $delta=s-a$. Constant $W=23,b_min=s=4,a=3,sigma=0$ gives 19. A mean difference estimated after termination does not certify any prefix. The exhaustive check concerns the scalar upper path. A second check read 143,309 boundaries in the partial-service and camera trials and verified the recorded capacity and residual accounting of partial policies. Reconstructing net arrivals from those traces is a diagnostic, not a prospective estimate.

For a stochastic version define $X_i=A_i-c_i$ along surviving misses. If, conditional on the history including the current miss, $E[exp(theta X_i)]<=exp(-eta)$ uniformly over histories for some fixed $theta,eta>0$, then $Pr(N>j)<=min(1,exp(theta(U_0-b_min)-eta j))$ for the initial run $N$. Iterate conditional expectations with the survival indicator, then use the strict backlog inequality and Markov’s bound. A positive exponential moment estimate on a pooled trace cannot establish a uniform conditional bound. In an engineered system one could instead enumerate a finite workload automaton, upper-bound the conditional moment in every reachable state using its specified transition law and take the worst value. We have no such law for the movies. The argument uses standard service-envelope reasoning [9]; its role here is to specify what must be measured at the map boundary.

#pagebreak()
= Predicting recovery before reading test scans

Can the bound predict delivery in a different map? We specified a service schedule and an observation contract before reading the test scans. We used the fr079, Intel and MIT test splits distributed with IR-MCL [12]. Earlier work used training scans at these sites. No test range vector duplicated a training vector at its site. We formed consecutive disjoint windows of 16 scans, discarding only incomplete tails (15, 6 and 2 scans). All 75 windows start cold. They are not 75 independent environments.

== A contract that can be checked at the input

Split the ordered beams into 32 consecutive sectors. In each sector retain the nearest positive return under 8 m in 5 cm bins, with a distinct missing or far code. A build tabulates the squared distance from each of 161 radial bins to this obstacle, capped at 25. An absent obstacle gives the cap everywhere. A valid sector must match its admitted bin. The first observation fills every input while the computed profiles remain cold. Then four consecutive sectors are replaced per tick, sweeping forward or backward according to window parity. This limits arrivals to four. A complete map answers for the admitted observation, not necessarily the latest scan. Stale unobserved sectors are the price of the contract.

On each miss the builder commits the first $b_i$ dirty sectors. Rotate the schedule $(6,9,7,10)$ through its four phases. From a cold demand of 32, the predicted first delivery index, counting the initial query as zero, is no later than
$ j^* = min {j : sum_(i=0)^j b_i >= 32+4j}. $
This gives 7, 6, 7 and 6, versus 13 using only minimum service. Even without arrivals the first possible index is 3. We locked zero violations and a median excess of at most two ticks at each site, pooling phases uniformly within each site. A separate set-based replay checked invalidation and committed work. Every delivered profile was checked directly against its obstacle.

#data(([Site],[Windows],[Schedules],[First, median / max],[Median excess],[Unrestricted censored]),
[fr079],[59],[236],[4 / 7],[2],[230 / 236],
[Intel],[11],[44],[6 / 7],[1],[44 / 44],
[MIT],[5],[20],[6 / 7],[0],[20 / 20])
#caption[*Table 3. A prospective recovery bound.* Each window supplies four paired phases. The last column counts full-scan schedules without delivery by index 15. Those trials are right censored, not measured 16-tick recovery times.]

All 300 scheduled cases met the bound. Constant service of eight gave a maximum of six ticks at each site. Reversing repair order also met the variable bound. With full scans every schedule exceeded the four-arrival contract on at least one boundary and all exceeded the original prediction. Atomic rollback cannot build a cold map of 32 sectors at these budgets. That control follows from the design. The nontrivial observation is the amount of slack in an enforceable bound. We have not established a distributional law for unrestricted arrivals.

#pagebreak()
= When a different direction costs nothing

The recovery contract allows a map to represent older inputs. We revisited the same 75 laser windows with a steering request at every tick and the four original capacity phases. Each query considers the six central sectors, 13 through 18. Let $L_t(j)$ be the number of initial clear 5 cm bins on the *current* scan, stopping before squared clearance falls below 25 bins² or after 60 bins. Stop has value zero. Choose the longest prefix with ties in order 15, 16, 14, 17, 13, 18. Stop when every prefix is zero. Before first delivery the plant would stop; on later misses it would repeat the last direction. No choice changes the recording.

For issued direction $a_t$, score $R_t = max_j L_t(j) - L_t(a_t)$. This opportunity cost separates geometrically equivalent choices from shorter clear prefixes. It does not measure travelled distance, collision probability or the cost of waiting. A risk-sensitive controller might prefer stopping.

#data(([Demand], [Count], [Changed], [Tied changes], [Loss > 0], [Mean], [95th pct.]),
[Delivered],[3,255],[1,985],[420],[1,565],[33 cm],[155 cm],
[Fallback],[1,545],[1,545],[0],[1,545],[260 cm],[300 cm],
[All],[4,800],[3,530],[420],[3,110],[106 cm],[300 cm],
[Local only],[4,800],[0],[0],[0],[0],[0])
#caption[*Re-evaluating each action on the simultaneous scan.* Four newly admitted sectors per tick, complete-map delivery and partial commitment, except the last row. Mean and percentile include zeros. The 300 schedules are repeated phases of 75 windows.]

Of 1,985 delivered changes, 420 tied for best, 145 lost just one bin and 816 lost at least 50 cm. The median loss over all deliveries was zero. Counting fallbacks increased mean loss because all misses here were cold starts. Over the 4,800 demands, the best fresh choice reached the 3 m cap 2,872 times. Differences beyond the cap are unobserved. This retrospective score uses the same decision objective that defined the reference.

== Ask only for the output the planner uses

Local rebuilding needs six fresh profiles, within the smallest budget. It reproduced all 4,800 reference decisions but cannot supply a full map. Full admission without narrowing the output delivered just seven times. Thus a service contract should specify both what is required on each release and how old the underlying observations may be. The supplement gives all admission widths and separates the effects of input age, missing replies and held commands.

#pagebreak()
= Is the local result an assembly artifact?

An earlier implementation copied every tile into a full field twice. We removed both copies. Using the same five host layouts and two passes as the earlier sweep, we requested squares of radii 3, 40 and 80 cells from four implementations. The two larger radii cover 0.8 and 1.6 seconds along each axis at 1 m/s with 2 cm cells. Adding the exact 16-cell halo at the largest radius covers the observation radius of 96. These demands test cost, not the value of planning further ahead.

At each scheduled 20 ms release, a producer sends the current position to a FIFO process. The worker generates the view, computes and materializes the exact requested square, chooses a move from its central neighbourhood and hashes all requested cells. A receiver timestamps arrival. At cutoff a software actuator takes that reply or repeats its last step. The next view depends on its new position. The controller and 20 ms deadline are unchanged. We randomized the 12 arms within each layout and pass, 80 releases per trial.

#data(([Radius], [Local crop], [All tiles], [Rollback], [Demand tiles], [Worst reply]),
[3],[0.99],[3.65],[3.47],[1.32],[8.35],
[40],[1.39],[3.95],[3.70],[2.24],[11.88],
[80],[2.20],[4.28],[3.83],[3.46],[10.28])
#caption[*Milliseconds from scheduled release to receipt.* Medians of ten trial medians and worst individual reply over all four methods. Rollback discards writes only on late worker completion. Demand tiles retain unqueried blocks and revalidate each before use. All arms returned the same field at matching positions.]

Local rebuilding had the lower median in every paired trial against each tiled method. Restricting validation and repair to requested tiles reduced the number of builds at radius 3 from 12,042 to 968 over 800 requests. At radius 80 it still required 9,282 builds. At that radius demand validation, updating, assembly and query took 122, 2,331, 19 and 55 microseconds respectively, using medians of trial medians. Updating, not assembling the requested output, accounted for the largest measured stage. The supplement reports all stages and ranges.

All 9,600 replies arrived by cutoff. We verified every digest against a full transform, all writes, timestamps and applied steps. The host did not exercise rollback. Across the earlier 3,200 and 7,200 requests and this comparison we observed no delivery benefit from retention. These trials reuse workloads on one general-purpose host. They supply no worst-case guarantee, field incidence estimate or evidence about a physical actuator.

#pagebreak()
= Scope, inference and reproducibility

== What the comparisons identify

The gate simulation estimates total effects of assigned disturbances and transaction semantics. A proposal that matches fallback is an opportunity for the causal chain to stop. Conditioning on observed misses, surviving to a particular trigger or crossing a frontier selects post-intervention states. None of the primary layout contrasts makes those exclusions. The supplementary timing comparisons limit transport. The locked 100 microsecond comparison was inconclusive. On recorded depth, mixed changes increased incremental cost without causing the proposed differential loss of service. No recorded movie can reveal what the camera would have seen after a different physical action.

Abstract interpretation of cache behavior already uses sets of possible contents [13]. Our transfer rule specializes that idea to prefix repairs, branches on delivery, and joins only at equal pose and held command. The distinction from earlier work [1–6, 9] is an explicit, checkable map from geometric state to loss patterns and an intervention on what survives a lost update. We do not claim priority for endogenous execution time, incremental distance fields, service curves or miss handling. The most transferable prediction is conditional: a tag flip can alter delivery only if the extra work crosses the available slack, and it can change that command only if fallback differs. A scheduler can use this distinction to log committed work, remaining invalid items and actual command differences alongside latency. The data do not identify a universally superior scheduler.

== Analysis record

We used 10,000 paired layout resamples for percentile intervals. V7 used 192 layouts, V8, V14 and V15 used 64 each, and V11–13 used 128 each. Disjoint seeds share a generator. Later protocols were specified sequentially after earlier results, with no correction across the sequence. Host passes repeat inputs; intervals do not cover machine variability. The scan test, finite approximation and dispatch rules were locked locally. Local commits are not external preregistrations. The motivating timing studies failed joint or transfer tests (V1–4); V5 isolated locality and V6 failed its direction. V9 did not beat repair; projected changes were already inside the tested envelope. V10 was exploratory. All results remain in the accompanying archive. The service generalization, displacement analysis and exact stencil diagnostics are retrospective.

The supplement indexes the studies, timing stages and checks. The archive contains raw timing rows and manifests. Input movies are obtained from their providers. Independent automated checks are not human replication. An embedded follow-up needs actual task releases, preemption events, sensor motion and actuation under independently justified deadlines. Authorship and external replication remain open.

== References
#set text(size:8.55pt)
#ref(1)[Maggio M. et al. Control-System Stability Under Consecutive Deadline Misses Constraints. ECRTS (2020). doi:10.4230/LIPIcs.ECRTS.2020.21.]
#ref(2)[Vreman N., Cervin A., Maggio M. Stability and Performance Analysis of Control Systems Subject to Bursts of Deadline Misses. ECRTS (2021). doi:10.4230/LIPIcs.ECRTS.2021.15.]
#ref(3)[Cervin A. et al. Feedback–Feedforward Scheduling of Control Tasks. Real-Time Systems (2002). doi:10.1023/A:1015394302429.]
#ref(4)[Oleynikova H. et al. Voxblox: Incremental 3D Euclidean Signed Distance Fields for On-Board MAV Planning. arXiv:1611.03631.]
#ref(5)[Han L. et al. FIESTA: Fast Incremental Euclidean Distance Fields for Online Motion Planning of Aerial Robots. arXiv:1903.02144.]
#ref(6)[Millane A. et al. nvblox: GPU-Accelerated Incremental Signed Distance Field Mapping. arXiv:2311.00626.]
#ref(7)[Todorov E., Erez T., Tassa Y. MuJoCo: A physics engine for model-based control. IROS (2012). doi:10.1109/IROS.2012.6386109.]
#ref(8)[Felzenszwalb P. F., Huttenlocher D. P. Distance transforms of sampled functions. Theory of Computing 8, 415–428 (2012).]
#ref(9)[Le Boudec J.-Y., Thiran P. Network Calculus: A Theory of Deterministic Queuing Systems for the Internet. Springer (2001). doi:10.1007/3-540-45318-0.]
#ref(10)[Sturm J. et al. A benchmark for the evaluation of RGB-D SLAM systems. IROS (2012). doi:10.1109/IROS.2012.6385773.]
#ref(11)[Pazzaglia P. et al. DMAC: Deadline-Miss-Aware Control. ECRTS (2019). doi:10.4230/LIPIcs.ECRTS.2019.1.]
#ref(12)[Kuang H. et al. IR-MCL: Implicit Representation-Based Online Global Localization. IEEE Robotics and Automation Letters (2023).]

#ref(13)[Ferdinand C., Martin F., Wilhelm R., Alt M. Cache behavior prediction by abstract interpretation. Science of Computer Programming 35, 163–189 (1999). doi:10.1016/S0167-6423(99)00010-6.]
