#set document(title: "How a geometry cache turns observation changes into missed commands", author: "Research draft")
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
#text(23pt,fill:navy,weight:"bold")[How a geometry cache turns observation changes into missed commands]
#v(2mm)

*Abstract.* A change to a map can leave every requested distance unchanged yet alter a robot’s motion through the work it triggers. We studied this mechanism in a three-dimensional feedback simulation. When we suppressed six commands directly, clustered omissions produced more runs with contact than spaced omissions (33 versus 16 of 192 matched layouts). When we instead edited remote observations on those same schedules and withheld commands above a fixed refresh count, the ordering reversed (13 versus 31). For the specified edits, a transition bound predicted every overloaded cycle of the full-plane cache. Validating only rows within reach of current queries reduced the spaced condition to 14 contacts, equal in count to the unperturbed control. Separately, caching reduced measured decision time by 57.6% versus rebuilding on a moving-gate workload, but failed our joint completion and contact criterion. The reversal establishes a mechanism under a constructed workload and a count threshold. It does not establish a safety benefit on a robot or a correspondence between counts and hardware deadlines.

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
= Methods and inference

== Planner and plant
The binary world contains 88 by 48 by 36 cells. Four gates at forward coordinates 15, 30, 45 and 60 have 13 by 13 openings. Their lateral and vertical centers follow rounded sinusoids of amplitude three cells with independent phases. The planner receives a nonoccluded local crop, from four planes behind through eighteen ahead. It scores 121 straight candidate rays with slopes from −1 to 1 at increments of 0.2 on each transverse axis. Rounding the next 13 grid positions yields 1,253 distinct queries. Exterior transverse centers receive zero. A ray’s feasible prefix stops at squared distance below four. The score is 5,000 times the prefix length plus its summed squared clearances capped at 25, less the squared norm of the integer slope indices. Only the first step is requested. An empty best prefix commands zero.

V1 starts at (6,24,18), allows 88 ticks and checks a swept segment against occupied centers within 1.5 cells. V2 and subsequent dynamics studies use 0.1 m cells, a 1 kg sphere of radius 0.115 m, three sliding axes, no gravity, damping 20 N s/m and 20 N times each requested component. The state advances ten 10 ms substeps per decision. Gates are repositioned instantaneously before each decision; contacts are sampled during integration and after the final update. Episodes end at first contact, 6.9 m forward position or 95 ticks. Grid rounding, gate faces and damping can produce contacts even with correct queries. These are discrete simulator events, not physical measurements or continuous collision guarantees.

== Statistical units and locks
We resample matched layouts with replacement 10,000 times for percentile intervals. Two-sided paired sign tests omit ties. The four V1 primary time and completion contrasts each gave Holm-adjusted $p=1.86 times 10^(-9)$; this does not establish the additional contact criterion. V7’s sole primary risk contrast was spaced minus clustered full-plane validation. Other contrasts are descriptive. Seeds were disjoint across V1 (1000–1031), V2 (2200–2223), V4 (4200–4295), V5 (6100–6115), V6 (7300–7395) and V7 (8800–8991); the scene generator is shared. These locks are local commits, not third-party preregistrations. V1 and V2 analysis scripts were committed after measurement. Development timings that informed the 70 µs threshold were not completely archived.

#pagebreak()
= Scope and reproducibility

== Relation to previous work
Our geometry uses separable squared-distance transforms [1]. Voxblox, FIESTA and nvblox maintain three-dimensional fields [2–4]; EGO-Planner avoids computing a full field for local planning [5]. Our measurements compare exact implementations of one narrow query interface, not those complete systems. Control research already distinguishes missed-deadline patterns and actuator responses [6,7]. Our specific contribution is a testable mapping from a particular observation change to the command schedule and an experiment that changes the intervention site while preserving trigger times.

== Limitations and falsifiers
The proof relies on high overlap and synchronized edits across planes. Sparse uncorrelated noise, more dynamic objects, localized repair within planes or a scheduler that discards unfinished work can break the separation between three and twenty builds. Real workloads may never encounter these edits. The count model omits comparison cost; measured decision times do not validate that model as a hardware deadline. The geometry is small and densely backed. No high-resolution surface fusion, onboard processor or independently implemented robot controller was tested. A deployment claim would need paired runs with measured sensing and scheduling, contact instrumentation and independent scenes. Recorded depth alone cannot reveal which new views or contacts another action would produce.

== Availability
The accompanying repository provides the Rust and Python code, input digests, protocol amendments, measurements, trajectory records and verification commands. TUM recordings must be obtained separately. Automated independent reviews are documented in `REVIEW.md`. Human authorship, disclosures and journal submission are pending.

== References
#set text(size:9.5pt)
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
