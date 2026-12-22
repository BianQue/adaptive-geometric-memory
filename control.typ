#import "paper_style.typ": *
#let title = "How Stateful Geometric Computation Generates Control Deadline Misses in Robotic Feedback Systems"
#set document(title:title,author:"Research draft")
#show: body => paper(title,body)

*Abstract.* Two maps can return identical distances yet induce different motion if maintaining one map delays control. We test where that implication holds. In a moving-gate simulation, six scheduled command omissions produced more contact when clustered than spaced (33 vs 16 of 192). Applying the same schedules to remote map edits reversed the ordering (13 vs 31) when late work was committed. Rolling it back reversed the ordering again in a second cohort. A transition rule explains the delivered commands under a transform budget. A variable-service bound distinguishes recoverable delays from permanent loss of delivery. Neither predicts contact. The primary wall-time comparison was inconclusive. In four recorded depth streams a second, incremental voxel implementation incurred extra work from remote edits but missed none of 1,272 recorded intervals in any of three passes. A recovery bound held on 75 scan windows, yet 1,985 of 3,255 delivered choices differed from fresh. Rebuilding just the six queried profiles matched fresh throughout. Feedback tubes with a fixed loss mask enclosed the recorded states but rarely certified small deviations. At 20 ms, all 3,200 initial and 7,200 follow-up host replies arrived on time. We identify how a disturbance can arise, without establishing a field incidence or hardware benefit.

#image("volume_results/schedule_reversal.svg",width:98%)
#caption[*Figure 1. Direction of the contact contrast.* Positive means more contact with clustering. Each segment is a paired 95% interval. V7 and V11 use different layouts. All four rows charge transforms or impose omissions directly; none measures processor deadlines.]

= Where the disturbance enters

What produces a run of missed commands? Analyses of consecutive misses and recovery [1, 2] characterize the response to constrained loss sequences. Feedback scheduling already changes sampling periods using execution times and workload [3]. DMAC [11] uses the probability of miss subsequences to design a controller. We ask a narrower question. Holding the current geometric answer fixed, how does a write made on a late tick change which future commands arrive? This question matters when a robot moves while its map is being updated.

Incremental mapping systems such as Voxblox, FIESTA and nvblox [4–6] address mapping cost. We do not compare their performance. We instead intervene on the memory that records completed work, check the resulting delivery sequence, and replay that sequence with a different backend. The experiments identify a mechanism in one simulator, and test two points at which it can disappear in recorded scenes.

#pagebreak()
= Exact geometry, unequal work

== Observation, computation and control

Let $x_t$ include pose, velocity and the previous command; $o_t$ is the current observation and $m_t$ is the stored map. A query at $x_t$ requests a vector $q_t$. An exact backend computes the same $q_t$ whenever given the same state and observation, but its work $w_t$ depends on $m_t$. The controller proposes $u_t = pi(x_t,q_t)$. In the first experiment it issues $u_t$ if $w_t <= b_t$, otherwise repeats the last issued command. The plant advances under the issued command. The update rule decides which writes enter $m_(t+1)$ even if the proposal was withheld. Later queries, inputs and costs can therefore differ between runs.

Our first plant [7] is a 1 kg sphere of radius 0.115 m on three sliding axes with damping 20 N s/m and no gravity. Four gates at 1.5, 3, 4.5 and 6 m have 1.3 m square openings. Their centres follow independent rounded sinusoids (three cells of amplitude, 0.16 radians per tick) around layout-specific offsets. Gates move first. Each 100 ms tick applies 20 N per unit command component over ten 10 ms integration steps. Runs stop at first detected contact, a forward coordinate of 6.9 m, or 95 ticks. We check contacts in the integrator and at the final state. No continuous collision or physical safety claim follows.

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

A pilot prediction that clustered edits would be worse failed (V6). We then locked the opposite prediction for 192 new layouts (V7). Each layout received six scheduled ticks on a 60-tick circle, either consecutive or ten apart, sharing a uniform starting phase. We applied each schedule to command delivery directly or to the observation. All late work committed. Withholding above four transforms is a count intervention. Runs ending before the last scheduled tick remain in the assigned group.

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

V11 repeated the schedules on 128 new paired layouts. Over four builds, the controller either kept all refreshed planes or restored the last committed state. Both computed a proposal before withholding it. This models transaction semantics rather than CPU preemption.

#data(([Validator and writes],[Clean],[Clustered],[Spaced],[Clustered minus spaced]),
[Full, commit],[6],[7],[18],[−8.59 (−13.28, −3.91)],
[Full, roll back],[6],[95],[8],[+67.97 (59.38, 75.78)],
[Envelope, commit],[6],[6],[6],[0],
[Envelope, roll back],[6],[17],[7],[+7.81])
#caption[*Table 2. Contacts per 128 layouts.* Last column in percentage points. The full-validator paired interaction was +76.56 points (67.19 to 85.94).]

Suppose the window width is $W$, the robot moves only forward or stays, and there is no prefetch beyond the last committed window. At displacement $d$ from that window at least $min(d,W)$ planes are new. Once $d>b$ for constant $b<W$, rollback cannot advance the frontier. The same inequality then persists by induction even after the disturbance ends. Increased service, a reversal or a successful prefetch can break this argument. In 122 clustered rollback runs the frontier crossed the threshold, none recovered, and 89 ended in contact. Conditioning on crossing is descriptive. It is the paired assignment in Table 2 that identifies the effect of changing writes.

== When the processor really stops work

V12 made at most four transforms after initialization. Above capacity, one scheduler discarded the opportunity to build, one committed the four most forward dirty planes and one the four rearmost. None proposed a command from incomplete geometry. In 128 new layouts, clustered contact counts were 95, 40 and 65. Front service reduced contact versus discard by 42.97 points (34.38 to 51.56). With spacing, counts were 5, 12 and 15. Here front service increased contact by 5.47 points (1.56 to 10.16). Progress can displace a version needed again on the next tick.

V13 doubled capacity from one to two versions per position, at most 79,488 versus 158,976 persistent payload bytes. Exact matches promoted the latest hit; insertion evicted the least recently used version. On 128 further layouts, two versus one with front service gave 26 versus 46 clustered contacts and 5 versus 15 spaced. Under spacing, both two-version orders and discard matched over all 8,066 ticks. A single pulse leaves the clean static version available and the next two steps introduce at most two new and two gate planes. That part of the primary comparison was redundant by construction. Two versions still consumed 15,822 transforms versus 12,801 for discard. The count rule omits comparisons and memory traffic.

#pagebreak()
= A service bound with variable capacity

A useful recovery condition must refer to work that survives a miss. Let $D_i$ be the number of required invalid items before tick $i$, $0<=D_i<=W$. Delivery occurs exactly when $D_i<=b_i$. On a miss let $c_i$ count distinct current repairs that are committed ($0<=c_i<=D_i$). At the next boundary at most $A_i$ new invalid items enter or arise from edits, after accounting for usable prefetch. Invalidations of just-repaired items count as arrivals. Unrequested items can leave. Each surviving invalid item must be either residual or new. Consequently
$ D_(i+1) <= min(W, D_i-c_i+A_i). $
Committing only in-budget work gives $c_i=b_i$ on a miss; atomic rollback gives zero. A full write after overrun exceeds the in-budget cap and uses the actual $c_i=D_i$ in the same accounting. Prefetch that consumes service must be deducted before counting committed repairs. A future hit can only be credited once.

*Proposition 2 (prefix test).* Start with $U_0>=D_0$, at most $W$. For a proposed all-miss path, let $s_i$ lower-bound committed repairs on a miss and $a_i$ upper-bound arrivals. Set $U_(i+1)=min(W,U_i-s_i+a_i)$ while $U_i>b_i$. If $U_j<=b_j$, delivery occurs by tick $j$, assuming the episode continues. Conversely, in the scalar adversarial model with jointly attainable extremes, a run of $k$ misses is possible exactly when $U_j>b_j$ for every $0<=j<k$.

*Proof.* Along any surviving all-miss prefix, the right side is monotone in backlog. Replacing actual service and arrivals by their pessimistic bounds preserves $D_j<=U_j$. Conversely choose the largest allowed initial backlog, minimal repair, maximal arrivals and no disappearance except clipping at $W$. That path attains the recursion. Geometry can prevent simultaneous extremes; the necessity claim is only for the scalar model. We exhaustively checked 191,160 prefix tests for widths one to four, four ticks, budgets and arrivals zero to two, work-conserving partial service and arbitrary cancellations.

== Burst tolerance and feedback

A necessary condition to miss through index $j$ is $b_j + sum_(i<j) (s_i-a_i)<U_0$. If $b_j>=b_min$ and every surviving prefix satisfies $sum_(i<j)(s_i-a_i)>=delta j-sigma$, with $delta>0$, misses are at most $max(0,ceil((U_0-b_min+sigma)/delta))$. The condition can be verified on reachable states rather than independent arrivals. For example, under a held command, if map motion and edits add at most $a$ per tick except for a total burst of $sigma$, and each miss commits at least $s>a$, then $delta=s-a$. Constant $W=23,b_min=s=4,a=3,sigma=0$ gives 19. A mean difference estimated after termination does not certify any prefix. The exhaustive check concerns the scalar upper path. A second check read 143,309 boundaries in V12–15 and verified the recorded capacity and residual accounting of partial policies. Reconstructing net arrivals from those traces is a diagnostic, not a prospective estimate.

For a stochastic version define $X_i=A_i-c_i$ along surviving misses. If, conditional on the history including the current miss, $E[exp(theta X_i)]<=exp(-eta)$ uniformly over histories for some fixed $theta,eta>0$, then $Pr(N>j)<=min(1,exp(theta(U_0-b_min)-eta j))$ for the initial run $N$. Iterate conditional expectations with the survival indicator, then use the strict backlog inequality and Markov’s bound. A positive exponential moment estimate on a pooled trace cannot establish a uniform conditional bound. In an engineered system one could instead enumerate a finite workload automaton, upper-bound the conditional moment in every reachable state using its specified transition law and take the worst value. We have no such law for the movies. The argument uses standard service-envelope reasoning [9]; its role here is to specify what must be measured at the map boundary.

#pagebreak()
= Predicting recovery before reading test scans

Can the bound predict delivery in a different map? V34 specified a service schedule and an observation contract before reading the test scans. We used the fr079, Intel and MIT test splits distributed with IR-MCL [12]. Earlier work used training scans at these sites. No test range vector duplicated a training vector at its site. We formed consecutive disjoint windows of 16 scans, discarding only incomplete tails (15, 6 and 2 scans). All 75 windows start cold. They are not 75 independent environments.

== A contract that can be checked at the input

Split the ordered beams into 32 consecutive sectors. In each sector retain the nearest positive return under 8 m in 5 cm bins, with a distinct missing or far code. A build tabulates the squared distance from each of 161 radial bins to this obstacle, capped at 25. An absent obstacle gives the cap everywhere. A valid sector must match its admitted bin. The first observation fills every input while the computed profiles remain cold. Then four consecutive sectors are replaced per tick, sweeping forward or backward according to window parity. This limits arrivals to four. A complete map answers for the admitted observation, not necessarily the latest scan. Stale unobserved sectors are the price of the contract.

On each miss the builder commits the first $b_i$ dirty sectors. Rotate the schedule $(6,9,7,10)$ through its four phases. From a cold demand of 32, the predicted first delivery index, counting the initial query as zero, is no later than
$ j^* = min {j : sum_(i=0)^j b_i >= 32+4j}. $
This gives 7, 6, 7 and 6, versus 13 using only minimum service. Even without arrivals the first possible index is 3. We locked zero violations and a median excess of at most two ticks at each site, pooling phases uniformly within each site. A separate set-based replay checked invalidation and committed work. Every delivered profile was checked directly against its obstacle.

#data(([Site],[Windows],[Schedules],[First, median / max],[Median excess],[Unrestricted censored]),
[fr079],[59],[236],[4 / 7],[2],[230 / 236],
[Intel],[11],[44],[6 / 7],[1],[44 / 44],
[MIT],[5],[20],[6 / 7],[0],[20 / 20])
#caption[*Table 3a. A prospective recovery bound.* Each window supplies four paired phases. The last column counts full-scan schedules without delivery by index 15. Those trials are right censored, not measured 16-tick recovery times.]

All 300 scheduled cases met the bound. Constant service of eight gave a maximum of six ticks at each site. Reversing repair order also met the variable bound. With full scans every schedule exceeded the four-arrival contract on at least one boundary and all exceeded the original prediction. Atomic rollback cannot build a cold map of 32 sectors at these budgets. That control follows from the design. The nontrivial observation is the amount of slack in an enforceable bound. We have not established a distributional law for unrestricted arrivals.

#pagebreak()
#include "v42.typ"
#pagebreak()
= What recovery does and does not control

== A mechanical consequence of a changed command

Consider the free part of an observed trajectory. Replay its *recorded proposals*, including those withheld, through a second free integrator with the same initial state. Let $e_i$ indicate that the issued command actually differs from the proposal. The difference per axis has magnitude at most $2e_i$. With mass one, damping 20 and normalized force 20, a free substep of length $h=0.01$ s has
$ v' = rho v + (1-rho)u, quad x'=x+h v', quad rho=1/(1+20h). $
Differences obey the same equation, so after $k$ ticks the velocity difference in infinity norm is at most
$ 2(1-rho^10) sum_(i=0)^(k-1) rho^(10(k-1-i)) e_i. $
Every substep input has nonnegative velocity weights whose infinite sum is one. Summing over position updates gives each changed ten-substep command at most $2 times 10h=0.2$ m of position error per axis. Thus the peak position gap through tick $k$ is bounded by $0.2 sum_(i<k) e_i$ metres. For an isolated run starting at a common state, a service bound on misses also bounds this sum. A single successful delivery need not erase accumulated position error.

#data(([V11 schedule],[Write rule],[Peak gap (m)],[Upper bound (m)]),
[Clustered],[Commit],[0.100],[0.200],
[Clustered],[Rollback],[0.795],[1.800],
[Spaced],[Commit],[0.200],[0.800],
[Spaced],[Rollback],[0.100],[0.400])
#caption[*Table 3. Free response, post hoc.* Medians across 128 layouts per row. The first contact tick is excluded. An analytic replay checked 45,498 noncontact ticks in 768 full-validator runs including intact controls. Different runs have different lengths.]

The reference has no contacts and never recomputes its plan at the displaced position. A clean feedback policy could pick a different ray after a one-cell shift. The calculation therefore bounds a component of the control response, not the trajectory of a robot that received every command. An observed reversal in contact ordering remains an experimental finding.

== Why a camera invalidates the constant-arrival premise

With constant edit tag, the map can acquire at most three additional dirty planes per boundary from motion and gate updates. A camera can change visible cells on more planes at once. We tested this directly by counting current demand minus preceding residual work. This net increase is a lower bound on new work when previous items may vanish. If it exceeds three, the premise fails; a smaller value cannot prove the premise. We test the service assumption directly in a camera and separately impose a verifiable input envelope on laser scans.

#pagebreak()
= Feedback against a replanning reference

The free input comparison isolates a mechanism. Can a similar bound compare two controllers that both replan? In a retrospective analysis of the V11 full-validation traces (V38–40), use the intact trajectory of each layout as the reference. Its controller acts on its own positions. For the perturbed controller fix the recorded delivery mask, not the proposals. Start with the same velocity and any initial position within 1 mm on each axis of the nominal start. The uncertain controller replans at its own rounded pose on delivered ticks and holds its preceding action otherwise. We stop comparison before either archived contact or terminal truncation. For another starting point the statement only covers its contact-free prefix, within the map domain.

== Reachable decisions

Write $a=rho^10$ and $g=0.05(1-a)$. A free tick maps $(x,v)$ to
$ (x+g v+(0.1-g)u, quad a v+(1-a)u). $
All coefficients are nonnegative. Enclose positions, velocities and held commands componentwise. At delivery take all rounded cells whose rounding regions meet the position box, including both cells at ties. Evaluating the planner on this set bounds the next command. If it contains more than 64 cells or leaves the map, use the full command range. An ambiguity-only comparator uses the full range whenever two cells are possible. Applying the affine map to extrema encloses every free successor by induction. The largest possible componentwise displacement from the nominal position is an upper bound for the current tick, not a bound on later contact probability.

A tighter construction retains separate histories. Given a fixed sequence of commands, $x_t$ is a translation of the initial offset and $v_t$ is fixed. Intersect the offset box with each rounded cell translated back to the start. Keep its command and propagate the translation. If all feasible cells give the same command, no split is needed because the union of their intersections covers the incoming box. This last rule does not merge unrelated histories. Beyond 128 histories or outside the map we revert to the interval result. We include ties and small numerical padding; these are floating-point checks, not machine-certified interval arithmetic.

#data(([Edits / writes],[Exposed ticks],[Actually close],[Ambiguity],[Cell box],[Split],[Skip equal]),
[Cluster / keep],[4,705],[4,666],[44],[183],[256],[1,033],
[Cluster / rollback],[2,139],[1,089],[69],[101],[191],[289],
[Spaced / keep],[7,011],[5,712],[59],[426],[731],[1,513],
[Spaced / rollback],[7,297],[7,259],[47],[499],[897],[1,973])
#caption[*Table 3b. Ticks within 10 cm in infinity norm.* Count from the first miss on each common prefix. Actually close uses the recorded start; the four right columns require an upper bound for the uncertain start. Ticks are not replicates.]

The centre trajectories passed containment checks. In clustered commit, skipping identical commands increased coverage from 183 to 1,033 of 4,666 close ticks. Neither split rule certified half of the close ticks in both clustered arms. Long-horizon usefulness remains limited by distinct action histories and the fallback. Fixing the mask leaves a further problem open: an altered path can itself generate a different workload.

#pagebreak()
= When motion changes the delivery schedule

The preceding tubes answer a conditional question about a given miss sequence. A path perturbation can change the input to the cache. Even the set of positions generated under *every* disturbance with the nominal sequence forced can then omit a position that actually occurs. V45 gives a finite counterexample.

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

With two repairs and disturbances −1 then +1, no update arrives through tick 6. Position is zero. The forced set at that tick contains only 1–3 and 13–16. This refutes unconditional containment, not the earlier conditional bounds. The example is constructed. Its state count, sensor model and repair units do not describe the host scheduler.

#pagebreak()
= Two attempts to transfer the mechanism

== First returns in a moving camera

In V14 the camera moves with the sphere. At each of 18 forward planes, uniformly spaced rays with transverse slopes between −1 and 1 stop at their first occupied cell. Only these endpoints enter the new map. Unseen space is marked free. The simulation has feedback through position, but lacks calibrated noise, fusion and hardware scheduling. No remote edits are injected.

#data(([Ray grid],[Versions],[Net above 3],[Longest miss run],[Contacts],[Goals]),
[17 × 17],[One],[1,103 / 2,422],[25],[48],[16],
[17 × 17],[Two],[926 / 2,753],[18],[39],[25],
[33 × 33],[One],[1,033 / 2,038],[16],[54],[10],
[33 × 33],[Two],[1,033 / 2,072],[18],[55],[9])
#caption[*Table 4. Front service at four transforms per tick.* Each row covers 64 layouts. Net increase reached ten. A run of 25 misses is consistent with the failure of the premise for the 19-tick bound.]

The primary 33 × 33 difference was +1.56 points (−3.13 to 7.81). The second slot supplied just 101 older hits, compared with 1,100 at the lower resolution. On fixed trajectories of the unrestricted 33 × 33 controller, all 1,890 older hits at low resolution and 71 of 90 at high resolution were empty planes. Charging a transform for a constant field makes a second slot artificially valuable.

V15 therefore shared an immutable empty field, both avoiding that charge and leaving nonempty histories intact. On 64 new layouts the low-resolution contact counts went from 44 versus 39 to 23 versus 23 (one versus two versions). The primary high-resolution shared comparison was 42 versus 39; two minus one was −4.69 points (−10.94 to 0). It failed the strict bound. The data do not separate saved transforms from saved storage slots.

== Timing in the feedback loop

In V8 we timed geometry and choice within the same 100 ms simulated cycle, retaining writes. The first query was free. These slices are artificial CPU allocations. None includes observation, scheduling or integration. The six conditions were randomized within each layout and slice over five passes.

#data(([Slice],[Clean],[Clustered],[Spaced],[Spaced minus clustered, points]),
[70 µs],[96],[108],[141],[+10.31 (2.81, 17.81)],
[100 µs],[82],[85],[102],[+5.31 (−0.94, 11.88)],
[130 µs],[49],[48],[50],[+0.63 (−3.75, 4.69)],
[1,000 µs],[25],[25],[25],[0 (0, 0)])
#caption[*Table 5. Full validation.* Contacts in 64 paired layouts × five passes, resampling layouts after averaging their repeats. The prespecified 100 µs contrast failed.]

At 100 µs the five contrasts ranged from −4.69 to +15.63 points. In the spaced arm, 2,476 of 3,182 transitions and 1,057 of 13,435 stable boundaries missed; 1,623 of 3,533 misses changed force. Tag changes were neither necessary nor sufficient for actual lateness. The positive 70 µs result cannot replace the primary test.

#pagebreak()
= Do recorded cameras supply the disturbance?

Four Freiburg 3 depth streams [10] supplied consecutive frames. We used walking and sitting, each with static and moving (xyz) camera, in nonoverlapping chronological blocks. We replayed observations without pacing or a queue. Each budget was the gap from the current depth timestamp to the next, in integer microseconds. A measured call strictly longer than the gap withheld the movement but retained completed work. This is a replay rule, not evidence that a deployed camera has the same deadline. The virtual cursor never changes the recording.

== Natural inputs and a matched intervention

V29 used frames 0–159, initializing on the first and scoring 158 calls per recording. Zero or depth at most 2 m blocked an image pixel. We queried squared distances capped at 256 on the central 160 × 160 pixels. Expanding by 16 pixels gives an exact dependency region. A cursor moved one pixel per axis toward the first maximum in row order, or stayed on a miss. Maxima tied at the cap, so the tie rule matters. Thresholding, map work and choice were timed; PNG decoding, cursor motion and validation were excluded. Full, cropped, tiled and unconditional rebuild implementations agreed against an independent nearest-neighbour reference. With five repeats there were zero pure exterior changes and zero stable answer fields in 632 distinct transitions. Full validation and unconditional rebuild each missed four times per pass; crop never missed and tiling missed once across passes. This shows an area cost, with no identification of an exterior-only effect.

V30 used frames 160–319. For each transition independently we initialized memory either with the current image or with its entire halo current and its exterior from the preceding frame. The query was always the same current image. Both used the same cursor pre-state from an always-delivered path. We permuted eight calls per tick over three passes. This intervention manufactures the missing exposure. It does not estimate its prevalence.

#data(([V30 recording],[Eligible],[Only stale history late],[Changed steps],[Passes meeting rule]),
[Walking static],[158],[1],[0],[0 / 3],
[Walking xyz],[158],[2],[2],[3 / 3],
[Sitting static],[158],[2],[2],[3 / 3],
[Sitting xyz],[158],[2],[2],[3 / 3])
#caption[*Table 6. Full-field history intervention.* Counts per pass. Of 632 transitions, 476 allowed a move. The primary required a changed step in at least two passes on every recording.]

The seven losses occurred at 5.884–7.879 ms intervals. At frame 288 of walking static, target and cursor were both zero, so the missing delivery did nothing. Full median latency rose from 0.150 to 14.574 ms across the calls. Rebuild missed the same seven intervals in both arms per pass. Cropping and tiling missed none. All calls met a fixed 33.333333 ms budget. The effect is sensitive to timestamp gaps and cache initialization, and the four-recording criterion failed.

#pagebreak()
= Incremental occupancy in three dimensions

V32 allows ordinary local edits while intervening on additional remote work. Frames 320–639 provided 318 transitions per recording. We projected depth endpoints to a camera-relative $80 times 60 times 64$ lattice of 5 cm cells, focal length 525 pixels, principal point (319.5, 239.5), no fusion. Invalid and out-of-volume points are dropped. A cell is blocked if any occupied centre is within two cells. A Rust implementation increments or decrements integer support counts on the spherical stencil for each changed occupancy bit. Full and local binary dilation are independent rebuilds.

At each pre-state the probe selects a free member of its clipped 3 × 3 × 3 neighbourhood nearest a waypoint, breaking ties by flat index. It starts at (40,30,12); targets alternate every 80 ticks between (60,40,44) and (20,20,44). A miss or no free option means stay. Every contributor lies within three cells per axis of the pre-state. In a paired call, advance only the preceding exterior to current occupancy before timing, preparing consistent counts. Thus the same incremental code handles the same local edits without exterior deltas. The continuous full call and its pair start at the same probe position; only the former feeds the next pair. The hypothetical setup is uncharged. Both calls copy counts, project depth, update and decide. Full and local rebuilds follow their own trajectories. All queries agreed with independent checks.

#image("volume_results/histories.svg",width:99%)
#caption[*Figure 2. Call durations and recorded intervals on one Windows host.* Logarithmic bins. Left, the V30 full-field hit and forced rebuild. Right, V32 all incremental calls versus pre-advanced exterior. Timestamp gaps are replay budgets, not measured task releases.]

Of 1,272 transitions per pass, 449 changed both the local cube and exterior. Of these, 273 proposed movement. A separate diagnostic compared the previous and current maps at fixed pose and waypoint: 359 touched the exact stencil union, 324 changed query bits and 109 changed the proposal. These are different definitions of exposure. The median full-minus-paired difference on mixed calls was 87.9 µs (1,085 of 1,347 positive). By randomized call order it was 115 µs when full came first and 59 µs otherwise. Cache warmth and excluded setup limit interpretation.

Neither incremental arm missed once. Minimum slack was 4.799 ms on mixed calls and 3.728 ms overall. The primary failed on all recordings. Local rebuild also met every interval. Dense rebuild missed seven times in 3,816 calls, changing three steps; this comparison changes the algorithm. Summed squared tracking error was 351,100 cell² per pass for incremental and local, versus 351,104, 351,505 and 351,505 for dense. No probe ended a tick blocked. All arms met 33.333333 ms. Extra work survived the change of map implementation; a delivery effect did not.

#pagebreak()
= Dispatch on a running host

V36 replaced retrospective thresholding with an actual periodic producer, FIFO worker process and software actuator on Windows. It asked whether work completed too late to affect the current motion would distinguish commit from rollback. A 2 cm grid and a limit of 1 m/s per axis imply one cell per 20 ms. We set the period and relative deadline to 20 ms before timing. This is a simulation design choice independent of measured runtimes, not an external device specification.

== Release, receipt and motion

At each nominal release the main process sends the current position and absolute deadline. The worker uses that position to clip a view of a 256 × 256 map of moving rectangles, static corners and walls. It computes squared clearance capped at 256 at a 7 × 7 neighbourhood. The probe minimizes squared distance to a target over neighbours with squared clearance at least four, including stay. Ties prefer clearance then index. It stays if none is eligible. The target changes halfway through the trial. Its next pose affects the next observation. A separate receiver timestamps the reply. At the nominal cutoff the actuator accepts only a reply timestamped by that deadline; otherwise it repeats the last velocity. We log actual wake time separately. The plant advances one simulation step even on late wake-up. This is neither continuous hardware actuation nor a hard real-time guarantee.

The worker either retains every completed map or rolls back if the worker finish timestamp exceeds the deadline. That timestamp precedes sending; a reply can be late in transit even if its map committed. Map tiles have 64 × 64 cores and 16-pixel halos. Additional controls rebuild all tiles or only the exact query crop. The worker includes observation generation, map work, choice and a field digest. We replayed positions, commands and cache writes and checked every queried value against explicit nearest occupied pixels. No synthetic background workload or shorter quota was introduced.

#data(([Method],[Median (ms)],[Range (ms)],[Worst call (ms)],[Late],[Lost steps]),
[Commit],[3.18],[3.02–5.20],[10.51],[0],[0],
[Rollback],[3.39],[3.10–6.08],[8.61],[0],[0],
[Local rebuild],[0.95],[0.82–1.00],[2.16],[0],[0],
[Dense rebuild],[3.50],[3.03–4.82],[8.73],[0],[0])
#caption[*Table 7. Nominal release to receiver timestamp.* Median and range of ten 80-tick trial medians per method. Five layouts each ran twice with randomized order. Worst call is across all 800 replies per method.]

All replies arrived before their deadline. The sampled actuator nevertheless woke up to 1.286 ms after the cutoff. We observed no worker rollback, so the paired lost-step criterion failed for lack of exposure. Commit and rollback each built 12,206 tiles versus 12,800 for dense. These data cannot rank the transaction rules under overload. Absolute releases, dispatch jitter and transport are observed here; the host scheduler's actual preemption events and physical actuator timing are not. Host utilization ranged from 9.3% to 40.7% across instrumented blocks. Other research processes were not isolated. The experiment supplies no measured bound on future latency.

#pagebreak()
= How far can local rebuilding suffice?

V48 kept the 20 ms period and deadline. Instead of reducing available time, we changed how much of the current field a consumer requests. For a speed limit of 1 m/s along each axis and a cell width of 2 cm, radii 40 and 80 span 0.8 and 1.6 seconds of possible travel from the current pose. Adding the distance cap of 16 cells to radius 80 reaches the full sensor radius of 96. These are explicit design demands. We have no field estimate of their frequency.

== Equal answers under three query contracts

Each worker returns a digest of the requested square clipped to the lattice. The plant uses the original central steering rule. Thus an extended consumer increases the work without making the extra queries necessary to steer. Local rebuilding transforms the requested square and its halo. For each queried cell any point omitted by that crop is beyond the cap. The tiled methods maintain the full map. On each call the worker assembles the square from the tile cores, including an extra full-field assembly in this implementation. We checked every digest against a separate global transform, replayed the cache tags and checked receipt times and actions.

#data(([Radius], [Local], [Commit], [Rollback], [Local − commit], [Worst receipt]),
[3],[0.97],[4.57],[3.80],[−3.59],[11.61],
[40],[1.36],[4.23],[4.14],[−2.82],[10.75],
[80],[2.21],[3.91],[4.12],[−1.81],[10.00])
#caption[*Nominal release to receipt in milliseconds.* First three columns after radius are medians of ten trial medians. The difference is the median of paired trial differences. Worst receipt is the maximum across the three methods and all calls at that radius. Five fresh layouts, two passes each, 80 ticks per trial. All nine arms ran in randomized order within each layout and pass.]

== The engineering claim that remains unproved

On this Windows host local rebuilding was faster than commit on all 30 trial pairs. The margin narrowed at the largest radius. All 7,200 replies arrived on time, so rollback never discarded a map and no late reply changed a command. The criterion requiring fewer late replies and fewer changed actions in both passes failed at every radius. V36 and V48 together expose no delivery benefit from retention. These are host observations, not a worst-case guarantee for other schedules or devices.

The design decision is conditional on the output contract. V42 admits a fresh local answer at minimum service, while complete-map delivery can require old inputs. V48 also favors the simple crop within the requested range. A full persistent field could serve other consumers, but their number, overlap, synchronization costs and acceptable age would have to be measured. The constructed rollback failure alone cannot justify that design.

#pagebreak()
= Scope, inference and reproducibility

== What the comparisons identify

The simulation estimates total effects of assigned disturbances and transaction semantics. A proposal that matches fallback is an opportunity for the causal chain to stop. Conditioning on observed misses, surviving to a particular trigger or crossing a frontier selects post-intervention states. None of the primary layout contrasts makes those exclusions. The timed host studies have different estimands. V30 controls history but changes the entire eligible cost at once. V32 removes exterior deltas in a consistent counterfactual while keeping real local changes. We observed intervals of 1.662–69.566 ms in V29, 5.884–68.202 ms in V30 and 5.715–94.148 ms in V32. No recorded movie can reveal what the camera would have seen after a different physical action.

The distinction from earlier work [1–6, 9] is an explicit, checkable map from geometric state to loss patterns and an intervention on what survives a lost update. We do not claim priority for endogenous execution time, incremental distance fields, service curves or miss handling. The most transferable prediction is conditional: a tag flip can alter delivery only if the extra work crosses the available slack, and it can change that command only if fallback differs. A scheduler can use this distinction to log committed work, remaining invalid items and actual command differences alongside latency. The data do not identify a universally superior scheduler.

== Analysis record

We used 10,000 paired layout resamples for percentile intervals. V7 used 192 layouts, V8, V14 and V15 used 64 each, and V11–13 used 128 each. Disjoint seeds share a generator. Later protocols were specified sequentially after earlier results, with no correction across the sequence. Host passes repeat inputs; intervals do not cover machine variability. The V34 scan test and V36 dispatch rules were locked locally. Local commits are not external preregistrations. The motivating timing studies failed joint or transfer tests (V1–4); V5 isolated locality and V6 failed its direction. V9 did not beat repair; projected changes were already inside the tested envelope. V10 was exploratory. All results remain in the accompanying archive. The service generalization, displacement analysis and exact stencil diagnostics are retrospective.

The supplement contains raw timing rows and manifests, protocols, executable checks and a separate inference study. Input movies are obtained from their providers. Independent automated checks are not human replication. An embedded follow-up needs actual task releases, preemption events, sensor motion and actuation under independently justified deadlines. Authorship and external replication remain open.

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
