#set document(title: "How geometric memory loses and recovers control updates", author: "Research draft")
#let navy = rgb("#16344a")
#let sea = rgb("#007664")
#set page(paper: "a4", margin: (x: 23mm, top: 24mm, bottom: 22mm),
  header: [#set text(8pt,fill:navy,font:"Libertinus Serif")
  COMPUTATIONAL STUDY #h(1fr) GEOMETRIC MEMORY  /  RESEARCH DRAFT #line(length:100%,stroke:0.45pt+navy)],
  footer: context [#set text(size:8pt,fill:navy); 22 December 2026  #h(1fr) RESEARCH DRAFT    /    #counter(page).display("1")])
#set text(font:"Libertinus Serif",size:11pt,fill:rgb("#1c2a36"),lang:"en")
#set par(leading:.61em,justify:true)
#set heading(numbering:none)
#show heading: set text(fill:navy)
#show heading.where(level:1): set text(size:17pt)
#show heading.where(level:2): set text(size:12pt,fill:sea)
#show raw: set text(size:9pt)
#let caption(body) = block(width:100%,inset:(left:3mm),stroke:(left:1.6pt+sea))[
  #set text(size:9pt,fill:navy)
  #body
]
#let tab = table.with(inset:5pt, stroke:(x,y)=>(bottom:0.4pt+rgb("#ced8df")),fill:(x,y)=>if y==0 {rgb("#eaf1f4")})
#text(9pt,fill:sea,weight:"bold")[COMPUTATIONAL ROBOTICS   /   RESEARCH ARTICLE   /   NOT PEER REVIEWED]
#v(3mm)
#text(23pt,fill:navy,weight:"bold")[How geometric memory loses and recovers control updates]
#v(2mm)

*Abstract.* A remote observation edit can preserve every requested distance but change motion by delaying control. We scheduled six omissions directly or edited observations at the same times in a three-dimensional feedback simulation. Across 192 layouts, clustered and spaced omissions caused 33 and 16 contacts; the ordering reversed for edits when late computations retained their writes (13 and 31). On 128 new layouts, rolling back late writes reversed the ordering again. We derive a condition for permanent loss of delivery and a finite recovery bound for partial updates. With four plane refreshes per cycle, retaining forward progress reduced contacts under clustered edits but increased them under spaced edits. In a camera replay, every older-version hit at low resolution returned an empty plane. Sharing a constant empty field removed the apparent advantage of retaining two versions at that resolution in a new simulation. On a simulated gantry, adaptive expiration failed against fixed 16-frame memory. A predictor with a matched mechanical prior placed 38 of 48 loads, falling to eight after a change of speed. Selecting between known clocks helped on the specified change but failed to transfer to unseen rates. Our primary timing transfer test failed, and a local repair baseline was faster than query filtering on two recorded depth collections. These results isolate a dependency on update semantics under a constructed workload. They do not establish robot safety or hardware speedups for the bounded policies.

#image("volume_results/delivery.svg",width:100%)
#caption[*Figure 1 | The intervention site changes the ordering.* Each point represents the same 192 simulated layouts. Left, commands withheld across runs. Right, runs ending in contact. Direct omission suppresses commands on scheduled ticks. The other two arms perturb the observation instead. They deliver a command unless more than four planes need refreshing after initialization. Lines connect paired conditions, not a continuous time axis.]

== Why the distinction matters
A controller that encounters the same distant artifact for six cycles can reuse its representation between the first and last cycle. Six isolated appearances repeatedly incur both insertion and removal costs. A command loss model that simply copies the input disturbance schedule misses these extra transitions. We test this explanation against paired executions and distinguish the geometry served, work performed and commands applied.

#pagebreak()
= A reversal in closed-loop simulation

== A failed prediction motivated the replication
We initially expected clustered edits to be more harmful than isolated edits. In a 96-layout experiment (V6), with the previous force repeated on an overrun, clustered edits produced zero contacts for both caches. The prespecified comparison failed. Spaced edits yielded nine contacts with full-plane validation and none with restricted validation. Of 1,102 missed full-plane commands in that condition, 551 fell outside an edit tick. With all 23 builds permitted, every trajectory matched its clean reference. This result suggested counting changes in the edit state rather than counting edited frames.

We then fixed the transition prediction and comparison before generating 192 further layouts (V7). Each received one randomly phased schedule of six consecutive ticks on a 60-tick circle and one with six ticks ten steps apart at the same phase. A cluster can wrap across the scheduling boundary. Trials stopped at first detected contact, goal or horizon. We kept early terminations and compared assigned conditions, without conditioning on how many triggers occurred before termination.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Condition],[Triggers seen],[Misses],[Contacts],[Goals],
[Clean],[0],[0],[14],[178],
[Direct, clustered],[1,123],[1,123],[33],[159],
[Direct, spaced],[1,124],[1,124],[16],[176],
[Full, clustered],[1,137],[456],[13],[179],
[Full, spaced],[1,087],[2,173],[31],[161],
[Envelope, clustered],[1,136],[30],[14],[178],
[Envelope, spaced],[1,120],[2],[14],[178])]
#caption[*Table 1 | V7 simulation.* Each row has 192 runs, including repeated layouts across conditions. Direct means a command intervention here, not the direct distance kernel. All misses repeat the last issued force. None of these rows uses wall-clock timing.]

The primary full-plane spaced minus clustered contact difference was 9.38 percentage points (paired bootstrap 95% interval 5.21 to 14.06). Nineteen layouts had contact only under spacing and one only under clustering (two-sided exact test, $p=0.0000401$). Direct suppression reversed the contrast: 22 clustered-only and five spaced-only contacts. The post hoc difference between these two spaced-minus-clustered contrasts was 18.23 points (11.98 to 25.00). This is a total effect of changing where the disturbance enters. The realized number of misses differs by design.

In the clustered and spaced full-plane arms, four and 26 runs ended before six triggers. Only 129/456 and 815/2,173 misses changed the applied force relative to the current proposal. For direct suppression the counts were 526/1,123 and 350/1,124. These quantities were reconstructed from clean geometry at recorded positions. Spacing, number of losses and effective changes in force all differ.

#pagebreak()
= Why changes rather than duration matter

At tick $t$ the planner receives 23 consecutive transverse occupancy planes, each 48 by 36 cells. We edit one voxel in every plane by toggling its occupancy at transverse coordinate $(1,18)$ if the current rounded lateral coordinate is at least 24, and $(46,18)$ otherwise. This is an edit to the observation, never to the collision world. Label the three observation states absent, low row and high row. An active disturbance can switch sides if the vehicle crosses the midline. The input is generated anew each cycle, so a sustained tag does not toggle the same bit back and forth.

*Transition bound.* Suppose consecutive forward indices differ by at most one, only two planes in a window can contain changing gates, and each overlapping plane is compared with the preceding observation. Outside those gates the clean world is static. On an unchanged tag, the full-plane cache builds at most three planes: at most one entering plane and two gate planes. On a changed tag it builds at least 20: at least 22 planes overlap and at most two of these are gate planes. Every remaining overlap has a bit changed by appearance, removal or switching side. The first observation is built unconditionally.

Thus a rule that suppresses a command for strictly more than $b$ builds, for any integer $3 <= b <= 19$, suppresses exactly on tag transitions after initialization. Identical initial conditions, deterministic feedback, identical delivery and committed writes imply identical next states by induction along any trace satisfying the assumptions. This is a single equivalence class of budgets for this implementation. It is not 17 separate replications. An implementation that aborts the refresh or reuses a nonadjacent snapshot need not obey the result.

== Testing assumptions and consequences
Across 35,441 full-plane ticks, all 34,865 noninitial boundaries met the one-cell displacement condition. There were no count-bound violations. The clustered trace had 456 transitions and the spaced trace 2,173; 215 and 1,086 misses, respectively, were outside trigger ticks. No edited query vector differed from the unperturbed vector evaluated at the same visited state. The proof predicts missed commands, not contacts. Contact risk also depends on the motion before and after a miss.

For spaced inputs the full-plane minus envelope contrast was 17/192 (8.85 points, 5.21 to 13.02); all 17 discordant pairs favored the envelope. Both envelope arms had the same 14 contact layouts. The 30 and two remaining envelope misses all occurred off trigger. A refreshed plane can store a remote edit while rebuilding for another reason; when that location later enters the comparison range, removal can still cost work.

#pagebreak()
= Exact geometry with deferred validation

== Query and update rule
Write $O_i$ for the occupied transverse grid points of plane $i$. For integer coordinates let $u=(y,z)$ and define the empty minimum as infinity. The stored field and the capped three-dimensional query are
$ F_i(u)=min(36,min_(v in O_i) norm(u-v)^2), quad D(x,u)=min_(abs(i-x)<=5) ((i-x)^2 + F_i(u)) . $
The central term never exceeds 36. A point six or more cells away on any axis cannot reduce the answer. The formula follows by separating the squared distance into axial and transverse parts [1]. Each build scans rows in both directions, then minimizes over eleven lateral offsets. We compute only the last axial minimum for each requested point. This is an unsigned distance to occupied centers, not a signed surface field or a reconstruction of unobserved space.

*Validity rule.* For the current batch take the range of requested legal lateral coordinates and expand it by five rows on both sides, clipping at the plane boundary. Compare those rows with the occupancy snapshot that produced each cached field. Agreement is sufficient: every omitted point differs by at least six in that coordinate. A skipped update must leave the snapshot untouched. Otherwise a change outside today’s range could silently become relevant tomorrow. A directed test inserts an obstacle outside the query range, brings it into range, moves away, deletes it and returns. The successive build counts are 23, 0, 1, 0 and 1. Both newly relevant changes are detected.

== An adversarial test of locality
For 16 additional seeds we evaluated 64 moving query centers each, without executing actions (V5). A remote edit sequence alternates a far voxel in every plane. Unmodified moving gates and distributed moving clutter are controls. The query vectors agree with a dense Euclidean transform throughout, and edited and clean moving-gate answers agree. Times below include distance evaluation and action selection.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Input],[Full plane (ms)],[Envelope (ms)],[Builds, full / envelope],
[Moving gates],[45.76],[45.25],[2,048 / 2,048],
[Remote edits],[102.79],[46.59],[23,552 / 2,337],
[Distributed clutter],[98.12],[98.70],[19,106 / 18,820])]
#caption[*Table 2 | V5, median of five totals.* Only the designed remote condition met the 10% and separation rule (102.50–110.41 vs 44.89–48.04 ms). Ordinary workloads showed overlapping ranges.]

#pagebreak()
= What measured latency did and did not predict

The preceding count intervention followed an unsuccessful control hypothesis. We first timed three optimized Rust kernels under a shared Python controller (V1). Rebuild performs all transverse transforms. Full-plane cache compares the source bytes and refreshes changed or new planes. Direct tests bit-packed rows in increasing absolute offset, reusing unchanged input planes and pruning by the current distance. None of these arms uses the later envelope optimization. The outputs agree without a time limit.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Kernel],[Decision (ms)],[Range (ms)],[With observation (ms)],
[Rebuild],[202.54],[183.23–240.57],[308.96],
[Full-plane cache],[85.78],[82.96–107.89],[187.88],
[Direct],[434.72],[405.08–528.99],[541.66])]
#caption[*Table 3 | V1 moving gates, no time limit.* Median of five pass totals, 32 layouts per pass. Last column adds initialization, updating the simulated scene and copying the local observation. Simulation of motion and logging are excluded. Timings describe one host.]

The cache reduced median decision time by 57.6% versus rebuilding and 80.3% versus direct. Geometry time alone was 45.0 versus 158.3 ms for rebuilding. Both time comparisons favored the cache on all 32 seed means. Distributed motion largely removed the advantage (110.76 vs 121.58 ms, overlapping ranges). The compiled comparison controls for arithmetic and language against rebuild. Spatial tree, dense transform and invalidated output slab controls ran on only two seeds per family; they do not establish superiority over optimized external systems.

== The primary control test failed
We selected a 70 µs compute allowance between development latencies. When a decision missed the cutoff, the kinematic model held position. Both baselines missed all 14,080 moving-gate ticks apiece and stayed at the start. Cache completed 156/160 runs with one contact; each baseline completed none with zero contacts. The completion difference was 97.5 points (95.0 to 99.4), but the no-increase contact rule failed. This comparison mainly detects the selected latency threshold. With 150 µs the cache completed 156 vs 148 for rebuild; seven of eight additional completions came from a single pass. At 1,000 µs all three completed 155/160. These are 32 layouts repeated five times, not 160 independent layouts.

#pagebreak()
= Feedback with inertia and missed commands

In V2, a force-controlled sphere moved through moving openings in MuJoCo [8]. The simulated controller period was 100 ms. We imposed artificial 100 or 130 µs computation allowances within this period; neither is a measured robot requirement. Late commands were replaced by zero force or by the previous force. Computation still finished and writes were retained. No deadline canceled work or advanced the simulation clock during computation. All subsequent observations used the resulting physical state.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Allowance / fallback],[Goals],[Contacts],[Timeouts],
[Unlimited],[115 / 115],[5 / 5],[0 / 0],
[100 µs, zero],[115 / 82],[5 / 4],[0 / 34],
[100 µs, repeat],[110 / 76],[10 / 19],[0 / 25],
[130 µs, zero],[115 / 109],[5 / 6],[0 / 5],
[130 µs, repeat],[115 / 113],[5 / 7],[0 / 0],
[1,000 µs, zero],[115 / 115],[5 / 5],[0 / 0])]
#caption[*Table 4 | V2, full-plane cache / rebuild.* Each cell reports totals over five passes of 24 paired layouts. At 100 µs, 97 and 93 of 120 rebuild runs moved forward at least one metre under zero and repeated force respectively. The joint prediction failed under zero force.]

At 100 µs, completion rose by 27.5 points with zero force (seed interval 20.8 to 34.2) and 28.3 with repeated force (22.5 to 34.2). Differences between passes ranged from 0 to 75.0 and 8.3 to 66.7 points, respectively. During these measurements the V1 verification process was active. Bootstrap intervals over layouts condition on the observed passes and understate machine-to-machine uncertainty. At unlimited time all five contact runs per arm came from one layout, seed 2200. Grid scores are not guarantees of clearance for a moving body.

== Holding delivery fixed
We replayed each of 1,440 V2 miss schedules with the opposite backend (V4). All 93,094 ticks matched the recorded proposals, commands, distance digests, goals and contacts. The maximum absolute position and velocity discrepancy was zero. This intervention isolates the backend under imposed delivery. It does not say the alternate backend would naturally generate the same timing.

#pagebreak()
= Observations and generalization

== Sensor replay narrows the computational claim
We projected the first 100 temporally sorted depth frames from each of three TUM RGB-D sequences [9]. This is reuse of previously studied recordings. With a nominal 525-pixel focal length and principal point (319.5, 239.5), every fourth pixel on both axes contributes its measured endpoint to a camera-relative 10 cm grid. We ignore invalid depths and treat all cells lacking endpoints as unoccupied. The query origin remains fixed. Neither pose fusion nor free-space reconstruction is assumed. We compare only numeric answers and processing times. The imaging system did not observe any execution by our planner.

#align(center)[#tab(columns:(auto,auto,auto),align:(left,right,right),
[Sequence],[Rebuild total (ms)],[Cache total (ms)],
[Desk],[35.14 (32.83–51.18)],[29.98 (27.46–51.25)],
[Plant],[33.79 (29.11–43.19)],[29.57 (23.08–31.98)],
[Cabinet],[44.84 (39.12–51.57)],[35.70 (25.15–43.22)])]
#caption[*Table 5 | V3 forward replay.* Five pass medians and ranges from decoded depth through projection and action, including initialization. I/O and image decoding excluded. The cached method built 1,084, 939 and 739 planes respectively versus 2,300 per sequence for rebuild.]

All three median reductions exceeded 10%, but every pair of ranges overlapped, failing the transfer gate. Projection alone accounted for 21.15, 20.34 and 26.00 ms of the cache medians as measured separately. Reverse playback checks ordering sensitivity on the same frames. It supplies no independent observations.

== From direct omission to observation edits
Before V6 we applied the two six-trigger command schedules to 96 other layouts (V4). Replacing a command by zero force yielded 10 clustered vs one spaced contact; repeating force yielded 20 vs eight. The hypothesized interaction was 3.13 percentage points (−5.21 to 12.50), inconclusive. We then restricted the count experiments to repeated force. In V7 the direct control reproduced the ordering, but spacing observation edits caused more missed deliveries than grouping them. We do not infer that six isolated command losses are worse than six consecutive ones. We find that six isolated edits can cause *more than six* losses.

#pagebreak()
= Testing the transition rule against a clock

V8 applied the V7 observation edits to 64 new layouts and retained all writes. After a free initial decision we compared measured query plus choice time against each of four inherited slices. At each slice and layout we randomized six conditions over five passes. We recorded the actual proposals, issued forces, distance digests and continuous states. The slice is a synthetic CPU allocation within the simulated 100 ms cycle. Neither observation nor physics was timed. Average system CPU utilization ranged from 27.6% to 34.9% across passes.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Slice],[Clean],[Clustered],[Spaced],[Difference in points (95%)],
[70 µs],[96],[108],[141],[+10.31 (2.81 to 17.81)],
[100 µs],[82],[85],[102],[+5.31 (−0.94 to 11.88)],
[130 µs],[49],[48],[50],[+0.63 (−3.75 to 4.69)],
[1,000 µs],[25],[25],[25],[0 (0 to 0)])]
#caption[*Table 6 | Measured slices, full-plane contacts.* Each count is over 320 runs. Differences are spaced minus clustered, first averaging the five paired differences per layout. Intervals resample layouts and condition on the measured passes. They do not include uncertainty over future host load.]

== The primary timing prediction failed
Even the intact arm had 30% contact at 70 µs versus 7.81% at 1,000 µs. At 100 µs, pass differences were +1.56, −4.69, +15.63, +1.56 and +12.50 points. The interval included zero and one pass reversed. We retain this test even though all five 70 µs differences were positive. In the spaced condition, 2,476 of 3,182 tag changes missed delivery versus 1,057 of 13,435 stable boundaries. The count rule held, yet a transition was neither necessary nor sufficient for a timing miss. Of 3,533 missed commands, 1,623 altered force. Envelope validation yielded 74 spaced contacts versus 102 for full planes (secondary difference 8.75 points, 2.19 to 15.63).

Clean rebuild replay with the recorded delivery masks reproduced all 440,999 ticks, including commands, contacts and goals; continuous states agreed within $10^(-10)$. A separate dense distance transform checked 25,585 distinct layout, tick and rounded-position combinations. This tests invariance conditional on the mask. It does not predict the mask of a different machine.

#pagebreak()
= When filtering cannot save work

== A structural negative control
V9 used 16 disjoint adjacent pairs from each of 24 Bonn and eight Washington RGB-D sequences [10,11]. The files had been used in earlier archive studies. We verified the 1,024 input hashes and projected measured endpoints as in V3. After priming on the first frame, we timed the second decision including validation and choice, excluding projection. We averaged five-pass medians per pair with equal sequence weight. A compiled repair comparator locates the first and last changed rows, expands the output band by five, adds a five-row input halo and recomputes the affected band. It transforms the whole plane when the input band spans at least 40 rows. At distance cap six, rows beyond either halo cannot improve the minimum. The implementation passed 192 insertion, removal and band checks against dense transforms.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Source],[Full plane],[Envelope],[Band repair],[Rebuild],
[Bonn],[50.59],[51.50],[46.55],[111.79],
[Washington],[74.25],[73.52],[62.66],[106.49],
[Remote edits],[89.02],[38.70],[55.51],[90.98],
[Moving gates],[41.38],[41.01],[42.66],[105.06],
[Moving clutter],[79.15],[81.74],[78.79],[88.74])]
#caption[*Table 7 | V9 decision times in µs.* The final three rows use V5 controls, 63 subsequent views per seed. The recorded-source full versus envelope comparison was structurally null for update counts; the 10% timing target failed. These host measurements do not compare entire mapping systems.]

The full and envelope methods refreshed exactly 1,551 planes on Bonn and 1,540 on Washington. We recognized after measuring that the comparison could not produce a skip. In grid units, retained depths are at most 18.5 and the absolute projection slope is at most 319.5/525. The rounded lateral offset cannot exceed 11; the comparison region extends 18 rows either way. At most 19 planes can contain hits. Absence of a 20-plane event here says nothing about how often remote edits occur in a wider map.

== Restricting the directions
V10 kept these pairs and used the leftmost, central or rightmost horizontal slope separately, with all vertical slopes (123 queries each). For the central direction the envelope cut counts to 1,194 and 1,483, respectively. Geometry alone took 27.69 versus 26.62 µs for repair on Bonn and 66.72 versus 54.89 on Washington. Repair had a lower mean for every tested direction on both collections. The archives supply observations, not outcomes of these hypothetical actions.

#pagebreak()
= When a map can no longer catch up

V11 illustrates an absorbing failure of a deliberately weak scheduler without prefetch. It tests the effect of changing write semantics. At over four required transforms, every controller held the previous force. One kept all updates; the other rolled back the whole transaction. Both computed the proposal before deciding. These alternatives model write semantics, not preemptive execution. We crossed them with full and envelope validation in 128 new paired layouts. The edit phase was uniform and shared within each layout.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Validation and writes],[Intact],[Clustered],[Spaced],
[Full, keep all],[6],[7],[18],
[Full, roll back],[6],[95],[8],
[Envelope, keep all],[6],[6],[6],
[Envelope, roll back],[6],[17],[7])]
#caption[*Table 8 | Contact by transaction rule.* Each cell contains 128 runs. The clustered minus spaced full-plane difference was −8.59 points (−13.28 to −3.91) with writes retained and +67.97 (59.38 to 75.78) with rollback. The paired interaction was 76.56 points (67.19 to 85.94).]

== An absorbing failure of delivery
Let $W$ be the width of the forward window and $b < W$ the refresh budget. Assume monotone forward travel, fixed window offsets, no prefetch and no cached plane beyond the furthest previously committed window. If the center has advanced $d$ cells since that commit, at least $min(d,W)$ current planes are new. When $d > b$, atomic rollback leaves that frontier unchanged. Every subsequent forward or stationary decision has the same obstruction by induction. This proves loss of delivery even if the disturbance ends. It does not imply contact: a held command can also reach the goal. Reversal, prefetch, a budget increase or a change of policy can invalidate the argument.

Independent reconstruction of each stored plane from observation bytes found that 122 clustered full-plane rollback runs crossed this threshold; none regained delivery. Of these, 119 included a later or concurrent unedited tick in the blocked suffix, and 89 ended in contact. In spaced runs the maximum lag was two. The crossing count is a post-intervention diagnostic, not an estimate of the causal effect of crossing. The assigned comparison above retains all runs.

#pagebreak()
= Partial updates bound the loss of delivery

V12 enforced a limit on actual transforms, rather than computing all answers and then withholding them. A cold start builds 23 planes. Subsequently, if more than four are dirty, discard builds none; the two partial policies build exactly four, taking the largest or smallest forward indices first. Each completed plane is immediately usable on future ticks. No command is proposed from an incomplete field. The complete proposal on such ticks in the archive is from later diagnostic replay.

== A recovery bound
Let $D_t$ count dirty planes before service. For a fixed tag, movement by at most one plane and changes to at most two overlapping gate planes create at most three additional dirty planes. Any policy refreshing $min(b,D_t)$ distinct dirty planes and preserving the others satisfies
$ D_(t+1) <= max(0,D_t-b)+3. $
More generally replace three by a change bound $a < b$. While overloaded the backlog falls by at least $b-a$ per stable boundary, so at most $ceil((W-b)/(b-a))$ consecutive misses can occur within a constant-tag run. For $W=23$, $b=4$ and $a=3$ this is 19. A short run can end before recovery. A tag switch can reset the backlog. This argument covers exact full-plane matching, not a stale answer or a prediction of elapsed time.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Schedule],[Policy],[Misses],[Longest run],[Contacts],
[Clustered],[Discard],[2,111],[59],[95],
[Clustered],[Front],[1,310],[12],[40],
[Clustered],[Rear],[1,456],[15],[65],
[Spaced],[Discard],[762],[1],[5],
[Spaced],[Front],[1,500],[2],[12],
[Spaced],[Rear],[1,562],[3],[15])]
#caption[*Table 9 | Bounded service.* Each row has 128 layouts. Longest run is the maximum number of consecutive misses, including across tag switches. All intact arms had five contacts and no misses.]

Front-first reduced clustered contact by 42.97 points versus discard (95% interval 34.38 to 51.56) and 19.53 versus rear (13.28 to 26.56). Under spacing it increased contact by 5.47 points versus discard (1.56 to 10.16). A controller can recover sooner from sustained changes yet make brief disturbances more costly by overwriting a version it will soon need again.

#pagebreak()
= What retaining an old version buys

V13 compared four policies on 128 new layouts. Each keeps only the current 23 positions. The single-version policies discard incomplete work or preserve the four most forward dirty planes. Two other policies use the same four-transform limit but retain two distinct versions per position, refreshing from the front or rear. They compare exact occupancy bytes, promote a hit to most recent, and evict the least recently used version when necessary. No scheduler receives the schedule or tag. This distinguishes loss of a useful old version from lack of update progress.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Policy],[Misses C / S],[Contacts C / S],[Peak bytes C / S],[Checks C / S],
[Discard],[2110 / 757],[96 / 5],[79488 / 79488],[102965 / 174024],
[Front, one],[1343 / 1459],[46 / 15],[79488 / 79488],[146773 / 167723],
[Front, two],[941 / 757],[26 / 5],[155520 / 120960],[167164 / 189044],
[Rear, two],[985 / 757],[29 / 5],[138240 / 96768],[161500 / 181590])]
#caption[*Table 10 | Version retention.* C and S denote clustered and spaced edits. Each cell compares 128 runs per schedule. Checks count plane comparisons. The maximum persistent payload is 23 or 46 versions of 3,456 bytes each, excluding allocator overhead, metadata and temporary arrays. Totals depend on termination. All intact arms had three contacts and no misses.]

== Reversion and its price
Compared with discard, two versions with front priority reduced clustered contact by 54.69 points (95% paired interval 46.09 to 63.28). The spaced control tied by design: a single remote pulse leaves the preceding clean version available on static overlaps. At most two entering and two gate planes then need rebuilding. Discard and both two-version policies matched in every command, state and outcome over all 8,066 spaced ticks. Only the clustered contrast provides discriminating evidence. Against the same order with one version, the reductions were 15.63 points (9.38 to 22.66) and 7.81 points (3.13 to 12.50). At equal capacity, the front-minus-rear clustered interval included zero (−6.25 to 0.78 points). We cannot attribute the two-version result to front priority alone.

The second slot supplied 7,737 older-version hits in the spaced front-first arm. Matching the discard contact count still cost 15,822 subsequent transforms versus 12,801 for discard, and 189,044 comparisons versus 174,024 over 8,066 ticks each. Alternating between just two byte patterns favors retention; a third distinct observation can evict the needed one. The transform budget excludes the additional comparisons. This is a workload-dependent tradeoff, not a wall-time comparison.

#pagebreak()
= Changing the observation process

In V14 we removed the synchronized edits. A simulated camera followed the rounded position of the sphere. Along each ray we sampled 18 successive forward planes, rounded the two transverse coordinates to cells, and retained only the first occupied cell. Slopes in each transverse direction were evenly spaced from −1 to 1. The local map was rebuilt from the current endpoints with unseen space marked empty. This camera is a discrete visibility model without fusion or calibrated sensor noise. The same gate generator, physics and control law were used on 64 new layouts. Each policy produced its own future observations through motion.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Ray grid],[Policy],[Misses],[Contacts],[Goals],
[17 × 17],[Unrestricted],[0],[12],[52],
[17 × 17],[Discard],[1042],[56],[8],
[17 × 17],[Front, one],[801],[48],[16],
[17 × 17],[Front, two],[700],[39],[25],
[33 × 33],[Unrestricted],[0],[13],[51],
[33 × 33],[Discard],[874],[60],[4],
[33 × 33],[Front, one],[728],[54],[10],
[33 × 33],[Front, two],[745],[55],[9])]
#caption[*Table 11 | Visibility without injected edits.* Each row represents 64 runs. The unrestricted method rebuilds all 23 planes. Other policies charge up to four refreshes per tick after initialization, including empty planes. Misses are summed over trajectories of different lengths.]

== The primary camera comparison failed
With 33 × 33 rays, two versions minus one gave +1.56 percentage points in contact (95% paired interval −3.13 to 7.81). Two layouts had contact only with two versions and one only with one. With 17 × 17 rays the difference was −14.06 points (−25.00 to −3.13). This secondary contrast does not replace the primary. The recovery bound does not apply to these sensors. The one-version policy missed 25 consecutive decisions at the lower resolution.

We then fixed the positions and ticks to those of the unrestricted 33 × 33 runs and replayed both sensors at the same 3,452 noninitial boundaries. The two-version policy found 1,890 older versions with 17 × 17 rays and 90 with 33 × 33. Demand exceeded four refreshes on 851 and 1,491 boundaries, respectively. These are post hoc input comparisons. The replay fixes motion, so it supplies no counterfactual contact observations.

#pagebreak()
= When an old version is just an empty field

The camera changes the map even for a static object. To test the premise of the recovery bound we subtracted the previous unserved count from current demand at every noninitial boundary. This net increase is a lower bound on new work because previous work can vanish. With 17 × 17 rays it exceeded three at 1,103/2,422 boundaries for one version and 926/2,753 for two. With 33 × 33 rays the counts were 1,033/2,038 and 1,033/2,072. The maximum net increase reached ten. The 25 consecutive misses in V14 therefore do not contradict the conditional bound of 19.

In V14 the second slot supplied 1,100 and 101 hits during closed-loop operation at the lower and higher resolutions. On the separate matched paths, *all 1,890* low-resolution older hits and 71 of 90 high-resolution hits were empty planes. An empty input has a constant squared distance of 36 at every location. Returning that constant does not require a distance transform, yet V14 charged it as a refresh and let it occupy a version slot.

== An implementation control on new layouts
V15 crossed one versus two versions with charging every refreshed plane versus sharing one immutable empty field. Shared empty requests consume no build slot and leave nonempty histories intact. Both changes act together. The test uses 64 fresh paired layouts and the V14 sensor. A free first frame precedes each run. An independently ordered traversal reconstructed visibility and cache state. We checked issued commands, physical states, contacts and delivered proposals by replay against an unrestricted implementation under the same delivery mask.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Ray grid],[Ordinary, 1 / 2],[Shared, 1 / 2],[Unrestricted],[Old hits],
[17 × 17],[44 / 39],[23 / 23],[15],[0],
[33 × 33],[53 / 52],[42 / 39],[16],[14])]
#caption[*Table 12 | Empty-field ablation.* The middle three columns count runs with contact, out of 64 per condition. The last column counts matches to an older nonempty version in the two-version shared arm.]

With the shortcut, the primary higher-resolution difference was −4.69 points (paired 95% interval −10.94 to 0; three discordant pairs). The upper limit was not negative. At lower resolution, both shared policies issued 3,128 decisions and missed 103. The one-version ordinary arm spent 7,585 refresh units but ran only 4,441 nonempty transforms after initialization. Its shared counterpart ran 6,491 over a longer trajectory. Neither the number of hits nor the contact difference measures elapsed time.

#pagebreak()
= Evidence across the successive tests

#align(center)[#set text(size:9pt)
#tab(inset:2.5pt,columns:(auto,2fr,3fr),align:(left,left,left),
[Study],[Prediction or diagnostic],[Outcome and qualification],
[V1],[Faster and better control],[Time passed; joint control failed. Both baselines stayed at the start.],
[V2],[Completion without more contacts],[Failed under brake. Exploratory host timing.],
[V3],[Stable depth replay gain],[Failed; timing ranges overlapped.],
[V4],[Fallback interaction],[Interval included zero.],
[V5],[Filter distant edits],[Passed on constructed edits only.],
[V6],[Clustered edits increase contact],[Failed. The spaced result motivated V7.],
[V7],[Spaced edits increase contact],[Passed under count gating with all writes kept.],
[V8],[Timing transfer at 100 µs],[Failed; one pass reversed.],
[V9],[Envelope beats repair and full],[Failed. The full fan covers every projected change.],
[V10],[Narrower directions],[Exploratory. Fewer refreshes; repair still faster.],
[V11],[Rollback reverses the ordering],[Passed. Illustrates the absorbing frontier.],
[V12],[Front service beats discard in clusters],[Passed. More contacts under spacing.],
[V13],[Two versions versus discard],[Passed. Spaced control redundant by design.],
[V14],[Two versions in camera feedback],[Failed at the primary 33 × 33 resolution.],
[V15],[Two versions after sharing empties],[Failed. Upper endpoint was zero.],
[V16],[Transfer to a gantry],[Failed. One placement per policy at the primary cap.],
[V17],[Known travel limits],[Passed as a privileged feasibility control.],
[V18],[Persistent local occupancy],[Passed. A fixed overhead detour did better.],
[V19],[Reopening reverses retention gain],[Percentile gate passed; four discordances. Adaptive superiority failed.],
[V20],[Clear when disconnected],[Failed. Tied 16 frames over four settings.],
[V21],[Backoff on delayed cuts],[Failed. Secondary forecast test passed.],
[V22],[Forecast transfer],[Failed after a phase speed change.],
[V23],[Correct clock notification],[Passed with externally supplied rates.],
[V24],[Select from two known clocks],[Passed in the specified family.],
[V25],[Unseen rates and switch times],[Failed in both new conditions.],
[V26],[Information upper bound],[Post hoc; two complete schedules supplied.])]
#caption[*Table 13 | Decision record.* A pass refers only to the named local protocol. Later hypotheses used earlier findings. Neither successes nor failures are independent votes for a general algorithm.]

Exact geometry, timely delivery and task completion require separate tests. The service proof addresses delivery under bounded changes; it does not imply task completion.

#pagebreak()
= Changing the plant and the planning task

In V16 a Cartesian gantry traversed a 28 × 20 × 12 grid, picked up a payload on the left and carried it to the right between two oscillating shelves. The gripper occupied one cell before pickup. The load added its six axial neighbours. A six-neighbour A\* search replanned every tick from a local occupancy cube of radius eight, treating unseen cells as empty. The gantry moved one cell or waited if no decision was delivered. Shelf motion preceded the action. We checked intersection at both stages and stopped at contact, placement or 100 ticks. This tests a discrete transfer task without grasp dynamics.

For each nonempty horizontal plane the bounded policies built a transverse distance field, prioritizing heights nearest the gripper. Empty planes used a constant. We compared rejecting an oversized transaction with retaining partial service and storing one or two versions. A direct control expanded obstacles by the payload footprint without a transform. In the unrestricted arm a direct binary expansion and a separate distance calculation gave identical trajectories. A reverse search and separate box-membership calculation checked 10,523 delivered decisions and all outcomes across 49,564 ticks and 704 runs.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Policy],[Two],[Four],[Eight],
[Reject],[0 / 0 / 64],[1 / 1 / 62],[8 / 39 / 17],
[One version],[0 / 1 / 63],[1 / 8 / 55],[8 / 47 / 9],
[Two versions],[0 / 0 / 64],[1 / 14 / 49],[8 / 47 / 9])]
#caption[*Table 14 | Gantry transfer.* Entries are placements / contacts / timeouts over 64 layouts per arm. Columns give the nonempty transform limit after initialization. Both unrestricted methods gave 8 / 54 / 2. A low contact count may simply reflect a stationary gripper.]

The paired placement contrast was zero at every cap. The primary four-transform comparison had just one placement in each arm, on the same layout. This floor does not demonstrate equivalence. At four transforms, two versions had 1,108 old hits but 5,303 withheld actions. All 54 unrestricted contacts occurred when the shelves moved, before the next action. Caching the present scene cannot predict a future collision.

== A necessary condition with variable arrivals
Let $a_t$ count observed planes that changed since the preceding decision, including changes in visibility. For partial service, $D_t <= max(0,D_(t-1)-b)+a_t$. During $k$ consecutive misses, each of the first $k-1$ cycles serves $b$ planes. Starting at no more than $W$ dirty planes and ending above $b$ requires the intervening changes to sum to strictly more than $k b-W$. We checked every missed prefix for both partial policies (one and two versions) with $W=12$. This is a necessary workload condition, not a sufficient prediction of failure.

#pagebreak()
= A feasibility control with additional information

In V17 we compared the local snapshot with two global maps on 64 new layouts. The first supplied the current state of the entire workspace. The second marked every position within each shelf’s installed travel range as occupied. It used the shelf dimensions and travel limits, without future phases or executed trajectories. All three used direct footprint checks and the same planner, with no update cap. Supplying the travel range changes the planner’s information. It does not isolate the effect of retaining geometric history.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Map],[Placements],[Contacts],[Timeouts],
[Local snapshot],[6],[56],[2],
[Full snapshot],[5],[57],[2],
[Full travel envelope],[64],[0],[0])]
#caption[*Table 15 | Privileged feasibility control.* In the paired comparison against the full snapshot, 59 layouts improved and none worsened. The placement difference was 92.19 percentage points (95% paired interval 84.38 to 98.44). Full minus local snapshot was −1.56 points (−4.69 to 0).]

== Why the envelope can always succeed here
The workspace admits a fixed overhead detour. Heights start at zero. Shelves never reach above height eight, so the loaded gripper at height ten leaves even its lowest occupied cell at height nine. The starting column 13 and the two endpoint columns 2 and 25 are separated from the shelves in columns 6–10 and 17–21. The start and endpoints allow vertical motion without interference. Climb from height six to ten, translate to the pickup column and row, and descend to height two. This takes at most $4+11+7+8=30$ steps. Lift, cross and descend with the payload in at most $8+23+13+8=52$ steps. This path fits the 100-step horizon. The static map and unit costs let the planner decrease the remaining shortest-path distance on each move. The longest observed successful envelope route took 74 moves.

This example shows why a strong result can be uninformative about adaptive memory. The privileged planner has a guaranteed path in this generator. A lower ceiling or overlapping swept volumes could close it. The result gives no estimate of what a robot could infer about unknown mechanical travel from local observations.

#pagebreak()
= When forgetting opens a route

V18 changes the map given to the planner. In V13 a stored transform could serve only an exact match. Here each cell retains its last occupied timestamp. A union over $k$ frames treats it as blocked if it was occupied less than $k$ ticks ago, even if a later view shows free space. Each policy gets a radius-eight cube, but movement changes subsequent observations. All histories use direct footprint expansion and the same A\* rule, with no timing cap. The overhead route uses prior knowledge of the generator.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[History],[V18 placed],[V18 contact],[V19 ordinary],[V19 reopening],
[Current],[9],[119],[6],[4],
[4 frames],[11],[113],[5],[3],
[16 frames],[101],[27],[51],[48],
[All frames],[114],[14],[59],[0],
[Overhead prior],[128],[0],[—],[—],
[Backoff],[—],[—],[59],[49])]
#caption[*Table 16 | Placements with and without a temporary obstruction.* V18 uses 128 layouts. Four trials with four frames timed out. All contacts preceded the action. Each V19 column counts placements on the same 64 new layouts. Dashes mean untested.]

Persistent minus current placement in V18 was +82.03 percentage points (95% paired interval 75.00 to 88.28; discordant layouts 106:1, two-sided exact $p=1.33 times 10^(-30)$). The overhead detour succeeded everywhere. This does not establish that a long memory is necessary.

== A deliberately temporary obstruction
In V19 the second condition adds a solid section at column 9 for the first 9 to 21 ticks. Controllers have no release signal. Persistent minus current placement changed from +82.81 points (73.44 to 92.19) to −6.25 (−12.50 to −1.56). The paired difference between conditions was 89.06 points (79.69 to 96.88). Both percentile signs passed. *Only four pairs differed after reopening* (0:4, exact $p=0.125$). The negative sign alone is weak evidence. Persistent memory produced 62 timeouts, two contacts and 2,993 stationary decisions.

Backoff tries 100, 16, 4 and 1 frames until a route exists. Every one of the 1,140 retries after reopening stopped at 16 frames; none was needed on ordinary shelves. Reopening took 6,652 planner calls for 5,512 moves, with 11 contacts and four timeouts. With equal weight on both conditions within each layout, backoff minus fixed 16 was +7.03 points (−1.56 to 15.63; 15 positive and nine negative layouts). The criterion for improvement over every fixed window failed. A constructed obstruction demonstrates a failure mode, without estimating its frequency.

#pagebreak()
= Can direct evidence replace a shorter history?

The V19 opening can be anticipated without recognizing the door. At the initial pose the sensor sees rows 2–18 at column 9 over every height. After inflation, rows 1–18 are blocked, and the payload boundary excludes rows 0 and 19. No loaded path can cross that section if all occupied cells persist. An independent reviewer proposed a shortcut. Check once for a sealed payload section between pickup and start. If one exists, use 16 frames while loaded at column 10 or less. Otherwise keep all frames. Our post hoc audit reproduced all 9,499 V19 window choices, including the 1,140 shorter ones. The failed route probes were dispensable on this sample.

== Changing what the sensor can disprove
V20 crossed shelf height with the V19 opening on 48 new layouts. Full height removes the overhead route. A reverse breadth-first search breaks ties by smallest next cell index (height, row, column); the earlier A\* tie rule has changed. Each of 192 tasks admitted a path within the horizon in a separate search with perfect foresight and waits. Policies did not receive this information.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right),
[Policy],[Low],[Low + door],[Tall],[Tall + door],[Contacts],
[Current],[4],[5],[4],[4],[175],
[16 frames],[41],[34],[2],[1],[59],
[Persistent],[45],[0],[2],[0],[32],
[Overwrite],[7],[7],[6],[3],[159],
[Four clears],[10],[5],[4],[3],[143],
[Backoff],[45],[31],[2],[4],[90],
[Rescue],[45],[28],[3],[2],[58])]
#caption[*Table 17 | Selected V20 policies.* Placements per 48 layouts in each condition; contacts summed over 192. Low denotes original variable heights. The archive includes all ten fixed windows, from 1 to 100.]

Overwrite clears any visibly free cell; four clears requires four free observations since the last positive. Rescue deletes visibly vacated cells only when a persistent map gives no route, then retries once if anything changed. The primary required positive lower bounds and one-sided paired sign tests below 0.05 against every alternative. Rescue and fixed 16 both placed 78 loads (difference 0 points, −5.21 to 5.21, 11:10 layout signs). Backoff placed four more but incurred 31 more contacts than fixed 16. All 2,688 episodes were retained.

Rescue took 15,443 searches and 1,165 ms across episodes, compared with 14,007 and 1,086 ms for fixed 16 and 17,006 and 1,362 ms for backoff. These are single host totals including memory initialization, changes, footprint expansion and retries but excluding sensing, simulation and verification. Different trajectories and stopping times prevent a kernel speed interpretation.

#pagebreak()
= Prediction under a mechanical prior

V21 matched each of 64 full-height layouts with a second run in which a temporary section appears at column 4–6 after 2–5 ticks for 6–18 ticks. The first views are identical. The shortcut therefore defaults to persistent memory. Backoff and fixed 16 placed 21 of 128 each (difference 0 points, −4.69 to 4.69). Contacts were 83 versus 39. The joint primary failed. All tasks admitted a trajectory with foresight.

== Supplying the same model to three planners
The forecast arms know the two shelf bands, width and sinusoidal family. They select the first minimum of observed row disagreements at columns 8 and 19 over three amplitudes, 13 periods and 48 phases. The predictor sees neither hidden parameters nor the release schedule. It fits only bands seen so far. It uses observed occupancy now, carries current cells outside the bands and at column 6 into its forecast, and replans up to 60 steps ahead or the remaining horizon. Holding column 6 can also freeze part of a shelf. Static holds each fitted band at the current phase. Snapshot fits from only the current view and extrapolates. Both time and history are needed to interpret these ablations.

For free cells $F_t$, expand reachable cells $R$ to $F_t inter N[R inter F_t]$, where the closed neighbourhood includes waiting. This checks both pre-action and arrival occupancy. At first target reachability, propagate feasible sets backward and choose the smallest legal first index, waiting if unreachable. The goal is pickup or placement, not both jointly. A separate implementation propagated each possible first action forward to check the tie and arrival time. The simulator checks payload expansion at pickup. This discrete model does not test swept contact.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Model],[V21 paired],[V22 matched],[Speed change],[Random clock],
[Forecast],[102 / 4],[38 / 2],[8 / 39],[23 / 21],
[Static],[17 / 110],[7 / 41],[1 / 47],[4 / 44],
[Snapshot],[46 / 68],[10 / 34],[10 / 35],[12 / 33],
[Fixed 16],[21 / 39],[5 / 18],[8 / 6],[3 / 22])]
#caption[*Table 18 | Placements / contacts.* V21 aggregates 128 trials over 64 pairs. Each V22 column uses the same 48 new layouts with delayed sections. Remaining trials timed out. Only the first three rows share the additional mechanical prior.]

The V21 secondary forecast comparison gained 66.41 points (56.25 to 76.56) over static and 43.75 (31.25 to 56.25) over snapshot, with fewer observed contacts. This was a test of a supplied model, not discovery of dynamics from arbitrary sensors.

#pagebreak()
= When the fitted clock fails

V22 held the fitting rule and planner fixed. In one intervention the first shelf sped up to 1.6 times its original phase speed after tick 18 and the second slowed to 0.6 times. In another, both shared a clock advancing zero, one or two steps with probabilities 0.25, 0.50 and 0.25. Each layout shared the initial state, section location and wall-clock release across all conditions. Poses, forecasts and later observations could diverge.

#image("volume_results/clock_shift.svg",width:100%)
#caption[*Figure 2 | Paired outcomes on the same 48 layouts.* Each point is the forecast arm minus the named comparator in percentage points. Bars are 95% paired percentile intervals. Positive means more placements on the left but more contacts on the right.]

Compared with the matched clock, the speed change reduced forecast placement by 62.50 points (−75.00 to −47.92) and increased contact by 77.08 (64.58 to 87.50). Forecast minus snapshot was −4.17 points for placement (−16.67 to 6.25) and +8.33 for contact (−4.17 to 20.83). Neither contrast resolves a ranking. The prespecified transfer claim failed. On the random clock forecast exceeded snapshot placement by 22.92 points (4.17 to 41.67) with fewer observed contacts.

== What the counterexample identifies
The full-state reachability check found 48, 46 and 48 feasible tasks under the matched, changed and random clocks respectively. All remain in the analysis. The two impossible tasks cannot explain a loss of 30 placements. But reachability alone does not equate difficulty. The change alters how long passages remain open and the quality of a fitted sinusoid. V23 therefore holds each physical schedule fixed and varies only the assumed clock. These findings concern occupancy predictions; none establishes a benefit of a distance-field cache.

#pagebreak()
= Changing the forecast inside the same world

The speed intervention in V22 changed both the obstacle motion and the validity of the planner’s prior. In V23 we crossed two physical schedules with three beliefs on 48 new paired layouts. The ordinary planner assumes the original rates throughout. The announced planner assumes the two rates will change after tick 18, starting from its first plan. The notice planner receives the same information only at tick 19. These last two interventions convey correct information in the speed condition and misinformation in the constant-rate control. The controller still fits amplitudes, periods and phases from local observations. It has no future sensor stream.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,left,right,right,right),
[World],[Assumption],[Placed],[Contact],[Timeout],
[Original],[Ordinary],[33],[5],[10],
[Original],[Announced],[17],[23],[8],
[Original],[Notice],[18],[21],[9],
[Changed],[Ordinary],[8],[37],[3],
[Changed],[Announced],[28],[4],[16],
[Changed],[Notice],[26],[5],[17])]
#caption[*Table 19 | Forecast intervention.* Each row includes all 48 layouts. With full future knowledge, 48 original and 47 changed layouts had a feasible trajectory. The notice and ordinary traces agree through tick 18, including fitted candidate indices, states and actions.]

Within the changed world, notice increased placement by 37.50 percentage points (22.92 to 52.08; 19:1 discordant layouts) and reduced contact by 66.67 points (−79.17 to −52.08; 0:32). Both primary bounds passed. The same message in the original world reduced placement by 31.25 points (−45.83 to −16.67) and increased contact by 33.33 points (18.75 to 50.00). The paired placement interaction was 68.75 points (47.86 to 89.58).

== Interpretation
The schedule of obstacles is identical across beliefs within each world, even after the controller follows a different route. Thus incorrect motion assumptions alone can change outcomes in these simulations. The contact reduction is partly accompanied by timeouts: 17 instead of three. The comparison does not estimate an effect of automatically detecting a change. Correct notification supplies exact phase rates and the transition time; the model family still supplies the possible motions. Detection error, sensor ambiguity and computational cost all remain outside this contrast.

#pagebreak()
= Selecting a clock from observations

V24 supplied two candidate clocks but no notification. The possible change tick and both rates were known. For each clock and shelf we accumulated observed row disagreements for every candidate trajectory. At each tick we summed the two shelf minima and selected the lower score, keeping the ordinary clock on ties. Selection was reversible. Since both libraries agree through tick 18, no preceding observation can resolve the choice. Scoring used the current view before planning; an obstacle could already have struck the load before that observation.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[World],[Ordinary],[Notice],[Selector],[Ever switched],
[V24 constant],[41 / 1 / 6],[11 / 22 / 15],[41 / 1 / 6],[2 / 48],
[V24 specified],[10 / 35 / 3],[28 / 2 / 18],[28 / 2 / 18],[47 / 47],
[V25 constant],[37 / 3 / 8],[15 / 23 / 10],[37 / 3 / 8],[9 / 48],
[V25 specified],[7 / 36 / 5],[23 / 2 / 23],[24 / 3 / 21],[47 / 47],
[V25 novel],[15 / 26 / 7],[18 / 21 / 9],[13 / 24 / 11],[42 / 48],
[V25 reversed],[17 / 26 / 5],[8 / 33 / 7],[17 / 26 / 5],[12 / 48])]
#caption[*Table 20 | Placements / contacts / timeouts.* Every outcome includes all 48 layouts per row. The final column counts selecting the second clock at least once among runs reaching a decision at or after tick 19. Notice always imposes that clock at tick 19, even when incorrect.]

On the V24 specified change the selector gained 37.50 placement points (22.92 to 52.08) over ordinary. Contact fell by 68.75 points (−81.25 to −56.25); timeout rose by 31.25 (14.58 to 47.92). One run never reached a decision at tick 19. Among the 47 that did, median first selection was tick 19. The selector changed clocks 49 times in total. Two constant-world false alarms resulted in four switches without changing terminal categories. The empirical control criterion passed; this does not prove equivalence.

== When neither candidate describes motion
V25 kept both candidates fixed. New worlds switch after a tick drawn from 11–30. Speeds are uniform over 1.2–1.9 and 0.45–0.85, then exchanged between shelves in the paired reversed world. The novel placement contrast was −4.17 points (−16.67 to 8.33); contact differed by −4.17 (−20.83 to 12.50). Reversal gave identical paired terminal categories despite 12 runs selecting the alternative. The transfer gate failed. With foresight 43 and 46 of 48 tasks respectively were feasible. The specified change still gave a 35.42-point placement gain (18.75 to 50.00). Choosing between known alternatives did not demonstrate general adaptation.

In a post hoc paired trace check, 42 novel runs selected the second clock, 37 diverged in action from ordinary, and 17 changed terminal category. Under reversal the counts were 12, 5 and 0. We verified matching positions, payloads and accumulated losses through the first differing command. Later observations depend on the path.

#pagebreak()
= What could a local observer distinguish?

V26 reuses V25. Suppose the planner knows two complete possible sequences of maps, but not which is real. Could one policy place the load in both worlds? This is a stronger success criterion than an average over two trials and supplies vastly more prior information than our selector. We pair the original clock with the specified change, and the novel clock with its reversal. All 48 layouts remain in each row.

== A finite-horizon test
Work backward with two sets of states, for an empty and a loaded gripper. A predecessor must survive the present obstacle update, then legally wait or move to a surviving successor. Arrival at pickup forces expansion and transition to the loaded state. Reaching placement while loaded terminates successfully. At the horizon no unfinished state wins. Let $W_t^i$ denote the winning states if the true branch $i$ is given, and $J_t$ those from which a single policy wins both.

A state is revealing if the two predicted local occupancy cubes differ. At a revealing state the policy can choose separately, so membership in both individual winning sets is necessary and sufficient. At an unrevealing state the policy must take one common action, valid against the union of both obstacle masks, into a joint winning successor. Induction on remaining time proves the recursion: equal observed histories require the same action until revelation, and a distinguishing observation permits separate continuation policies. With no observations the union test applies throughout. At radius zero, any difference at the gripper centre already blocks one branch.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right,right),
[Pair],[Blind],[Radius 1],[2],[4],[8],[Informed],
[Specified],[44],[44],[44],[44],[44],[44],
[Novel / reverse],[39],[41],[41],[41],[41],[41])]
#caption[*Table 21 | Pairs admitting guaranteed placement.* The informed column requires individual feasibility in both worlds. A forward search checked reachability of a revealing state with two valid continuations. Radius zero matched blind throughout.]

All 44 jointly feasible specified pairs admitted one common path. Of 41 individually feasible novel versus reversed pairs, 39 did. The other two required feedback: observing even the immediate neighbourhood allowed separate continuations. On these samples radius one achieved the informed count. This decomposition concerns exact knowledge of two possible worlds. It cannot identify the cause of a particular learned or fitted policy’s failure.

An independent audit also found that, among 47 eligible speed trials per cohort, only 30 in V24 and 26 in V25 selected the second schedule at tick 19. One-band selection nearly reproduced both placement totals. Neither immediate detection nor the necessity of combining both bands follows from the endpoint gains.

#pagebreak()
= Methods and inference

== Planner and plant
The moving-gate world contains 88 by 48 by 36 cells. Four gates at forward coordinates 15, 30, 45 and 60 have 13 by 13 openings. Their lateral and vertical centers follow rounded sinusoids of amplitude three cells with independent phases. The planner receives a nonoccluded local crop, from four planes behind through eighteen ahead. It scores 121 straight candidate rays with slopes from −1 to 1 at increments of 0.2 on each transverse axis. Rounding the next 13 grid positions yields 1,253 distinct queries. Exterior transverse centers receive zero. A ray’s feasible prefix stops at squared distance below four. The score is 5,000 times the prefix length plus its summed squared clearances capped at 25, less the squared norm of the integer slope indices. Only the first step is requested. An empty best prefix commands zero.

V1 starts at (6,24,18), allows 88 ticks and checks a swept segment against occupied centers within 1.5 cells. V2 and subsequent moving-gate dynamics studies use 0.1 m cells, a 1 kg sphere of radius 0.115 m, three sliding axes, no gravity, damping 20 N s/m and 20 N times each requested component. The state advances ten 10 ms substeps per decision. Gates are repositioned instantaneously before each decision; contacts are sampled during integration and after the final update. Episodes end at first contact, 6.9 m forward position or 95 ticks. Grid rounding, gate faces and damping can produce contacts even with correct queries. These are discrete simulator events, not physical measurements or continuous collision guarantees.

== Checking bounded service
V11–V13 used the same circular phase design as V7 and repeated the preceding force on misses. For each trajectory we passed the miss mask to a clean, unrestricted simulation. We checked states, commands and outcomes, and checked clean query values with a dense transform. In V12 and V13 we checked delivered proposals and verified that missed ticks generated no proposal in the budgeted controller. We reconstructed updates from the underlying plane bytes using a separate routine. In V13 we also replayed the one-version policies with the V12 implementation. These checks share a simulator and do not independently validate contact dynamics.

== Statistical units and locks
We resample matched layouts with replacement 10,000 times for percentile intervals. Sign tests omit ties and are two-sided except in V20. The four V1 primary time and completion contrasts each gave Holm-adjusted $p=1.86 times 10^(-9)$; this does not establish the additional contact criterion. V7’s sole primary risk contrast was spaced minus clustered full-plane validation. Later tests were locked sequentially after earlier outcomes. Intervals are per contrast, without correction for the research sequence. Seeds were disjoint across V1 (1000–1031), V2 (2200–2223), V4 (4200–4295), V5 (6100–6115), V6 (7300–7395), V7 (8800–8991), V8 (10000–10063), V11 (12000–12127), V12 (14000–14127), V13 (16000–16127), V14 (18000–18063) and V15 (20000–20063); the moving-gate generator is shared across those dynamics studies. V16–V19 (22000–22063, 24000–24063, 26000–26127 and 28000–28063) use the separate gantry generator. V19–V25 resample whole layouts across conditions. V20–V25 used disjoint blocks starting at 30000, 32000, 34000, 36000, 38000 and 40000 (48 each except 64 in V21). These locks are local commits, not third-party preregistrations. V1 and V2 analysis scripts were committed after measurement. Development timings that informed the 70 µs threshold were not completely archived.

#pagebreak()
= Scope and reproducibility

== Relation to previous work
Temporal decay, planning around moving obstacles and predictive distance fields have precedents [12–14]. Our geometry uses separable squared-distance transforms [1]. Voxblox, FIESTA and nvblox maintain three-dimensional fields [2–4]; EGO-Planner avoids computing a full field for local planning [5]. Our measurements compare exact implementations of one narrow query interface, not those complete systems. Control research already distinguishes missed-deadline patterns and actuator responses [6,7]. Our specific contribution is a testable mapping from a particular observation change to the command schedule and an experiment that changes the intervention site while preserving trigger times.

== Limitations and falsifiers
The transition proof relies on high overlap and synchronized edits across planes. Sparse uncorrelated noise, more dynamic objects, localized repair within planes or a scheduler that discards unfinished work can break the separation between three and twenty builds. Real workloads may never encounter these edits. The count model omits comparison cost; measured decision times do not validate that model as a hardware deadline. The geometry is small and densely backed. No high-resolution surface fusion, onboard processor or independently implemented robot controller was tested. A deployment claim would need paired runs with measured sensing and scheduling, contact instrumentation and independent scenes. Recorded depth alone cannot reveal which new views or contacts another action would produce.

== Availability
The accompanying repository provides the Rust and Python code, input digests, protocol amendments, measurements, trajectory records and verification commands. TUM, Bonn and Washington recordings must be obtained separately. Automated independent reviews are documented in `REVIEW.md`. Human authorship, disclosures and journal submission are pending.

== References
#set text(size:8.7pt)
#let ref(n,body) = block(below:4pt)[#text(fill:sea,weight:"bold")[#n.] #body]
#ref(1)[Felzenszwalb, P. F. & Huttenlocher, D. P. Distance transforms of sampled functions. Theory of Computing 8, 415–428 (2012).]
#ref(2)[Oleynikova, H. et al. Voxblox: Incremental 3D Euclidean Signed Distance Fields for On-Board MAV Planning. arXiv:1611.03631.]
#ref(3)[Han, L. et al. FIESTA: Fast Incremental Euclidean Distance Fields for Online Motion Planning of Aerial Robots. arXiv:1903.02144.]
#ref(4)[Millane, A. et al. nvblox: GPU-Accelerated Incremental Signed Distance Field Mapping. arXiv:2311.00626.]
#ref(5)[Zhou, X. et al. EGO-Planner: An ESDF-free Gradient-based Local Planner for Quadrotors. arXiv:2008.08835.]
#ref(6)[Maggio, M. et al. Control-System Stability Under Consecutive Deadline Misses Constraints. ECRTS (2020). doi:10.4230/LIPIcs.ECRTS.2020.21.]
#ref(7)[Vreman, N., Cervin, A. & Maggio, M. Stability and Performance Analysis of Control Systems Subject to Bursts of Deadline Misses. ECRTS (2021). doi:10.4230/LIPIcs.ECRTS.2021.15.]
#ref(8)[Todorov, E., Erez, T. & Tassa, Y. MuJoCo: A physics engine for model-based control. IROS (2012). doi:10.1109/IROS.2012.6386109.]
#ref(9)[Sturm, J. et al. A benchmark for the evaluation of RGB-D SLAM systems. IROS (2012). doi:10.1109/IROS.2012.6385773.]
#ref(10)[Palazzolo, E. et al. ReFusion: 3D Reconstruction in Dynamic Environments for RGB-D Cameras Exploiting Residuals. IROS (2019). Bonn RGB-D Dynamic Dataset.]
#ref(11)[Lai, K., Bo, L., Ren, X. & Fox, D. A Large-Scale Hierarchical Multi-View RGB-D Object Dataset. ICRA (2011). Washington RGB-D Scenes, v1.]
#ref(12)[Macenski, S. et al. Spatio-temporal voxel layer: A view on robot perception for the dynamic world. International Journal of Advanced Robotic Systems (2020). doi:10.1177/1729881420910530.]
#ref(13)[Phillips, M. & Likhachev, M. SIPP: Safe Interval Path Planning for Dynamic Environments. ICRA (2011).]
#ref(14)[Finean, M. N., Merkt, W. & Havoutis, I. Predicted Composite Signed-Distance Fields for Real-Time Motion Planning in Dynamic Environments. arXiv:2008.00969.]
