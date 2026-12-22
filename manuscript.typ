#set document(title: "When should a planner forget collision geometry?", author: "Research draft")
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
#v(4mm)
#text(24pt,fill:navy,weight:"bold")[When should a planner forget collision geometry?]
#v(2mm)
#text(13pt,fill:sea)[The value of reuse across interrupted searches]
#v(3mm)

*Abstract.* A planner may revisit most of yesterday’s collision queries but still spend more time maintaining their answers than recomputing them. We instrumented A#sym.ast and Dijkstra searches on grids derived from recorded laser scans and compared exact strategies for building, repairing and forgetting collision masks. On three evaluation sequences, persistence avoided 53–72% of mask builds yet increased the geometric mean of A#sym.ast time ratios by 25.6%. On an external robot sequence, validation on first use avoided 85.2% of builds; the median time reduction was 2.8%, below a specified 10% target. We derive an exact schedule for a linear maintenance charge and bound the error of an adjacent-use approximation by the number of reusable words that bridge gaps. An interrupted search can make this bound nearly tight. Suppressing one solve per window in an offline stress test raised the approximation loss from zero to 785.5 build equivalents at a low charge. A causal predictor lost 798.8 units. Carrying the last nonempty demand estimate reduced its loss to zero by duplicating unconditional retention. These results distinguish a failure of demand prediction from a failure to amortize maintenance. They concern derived collision masks on recorded occupancy grids, with no actions executed.

#image("planner_analysis/builds.svg",width:100%)
#caption[*Figure 1 | Counting constructions can reverse the timing conclusion.* A#sym.ast site totals; lower is better. Above the separator: conservative invalidation vs reset (P1). Diamond: deferred validation vs epoch reset on SENA (P5), a different implementation. For time, dots are ratios of medians and bars span minimum numerator / maximum denominator through maximum numerator / minimum denominator. These are descriptive envelopes, not confidence intervals.]

== What is remembered?
A stored word answers 32 adjacent footprint tests. The source occupancy grid remains available throughout. Forgetting discards permission to use a derived answer; it neither erases sensor data nor simplifies the search graph. This distinction lets us ask when a memory policy changes computation while holding the path and every collision decision fixed.

#pagebreak()
= The cost of remembering

A map edit affects many robot configurations, most of which a goal-directed search may never examine. A planner can update those answers immediately, mark them invalid, or discard all previous answers and build only those requested. The right choice depends on both the set of edits and the next set of queries. We separate the decision to retain answers from the timing of geometric validation and from the cost of finding a path.

== Relation to prior work
D#sym.ast Lite reuses search information across related tasks [1]. Lazy lifelong planning combines incremental search and selective edge evaluation [2]. Dynamic grid representations maintain geometric quantities under map edits [3]; Nav2’s inflation layer is a concrete example of spatially bounded updates [4]. Here each solver starts anew. We change only the collision service beneath it. We neither benchmark those complete systems nor claim a new search algorithm. Likewise, the optimization below is a special case of maximum closure [5] and monotone comparative statics [6]. Our focus is the reduction from logged requests and geometric dependencies, and the measurable loss when a predictor ignores gaps between uses.

== Experimental units
We used four laser sequences distributed for IR-MCL [7] and one from the Mobile Robot Programming Toolkit (MRPT) [8]. The sensors and poses are recorded; grids, goals and searches are ours. The queries come from the running solver, not from random discs or the original robot’s controller. Intel Lab served as development data. Counts below include every retained map, including trivial goals and unreachable plans. A query is one call, including repeated calls at a cell.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right),
  [Sequence],[Windows],[Maps],[Zero cost],[No path],[A#sym.ast calls],
  [Intel Lab (dev.)],[12],[122],[0],[0],[265,738],
  [Freiburg 079],[12],[156],[0],[2],[21,454],
  [MIT CSAIL],[12],[71],[0],[0],[500,494],
  [IPBLab],[12],[156],[52],[3],[4,972],
  [SENA (P5)],[11],[143],[11],[0],[88,590])]
#caption[*Table 1 | Workload composition.* First four rows: original 20-record windows (P1). SENA forward is an external check using the same task construction. Zero-cost plans have coincident endpoints. Shorter windows result from stopping when the base leaves the interior.]

The first four rows give 505 maps and 1,010 solver calls. On the three test sequences, the number of A#sym.ast callbacks differs by two orders of magnitude. We weight sequences equally to avoid letting MIT determine the conclusion. The unit of transfer is at most a sequence, not a query. The capture sites were not sampled randomly, and only one new sequence entered P5.

#pagebreak()
= Exact answers, different maintenance costs

== Persistent words save builds but miss the time target
In P1 we required at least 25% fewer builds on each test sequence and a reduction of at least 10% in the geometric mean time ratio, also beating the best pooled fixed comparator. Conservative invalidation met the construction criterion on every sequence. It lost on median A#sym.ast time on all three, with a geometric mean ratio of 1.2563. The descriptive two-sided sign test gives $p=0.25$; even unanimous signs cannot yield a conventional 5% result with three units. The Dijkstra ratio was 1.0226. These data do not establish universal slowing.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
[Sequence],[Reset builds],[Keep builds],[Reset (ms)],[Keep (ms)],
[Freiburg],[3,024],[838],[0.769],[0.964],
[MIT],[14,296],[5,385],[14.199],[14.313],
[IPBLab],[1,230],[574],[0.287],[0.450])]
#caption[*Table 2 | P1, A#sym.ast.* Entries are totals over windows, with the median of nine totals for times. MIT ranges overlap (14.009–15.032 and 13.897–14.939 ms). On Freiburg and IPBLab even the fastest keep pass took longer than the slowest reset pass.]

Reset was the fastest pooled fixed policy. Relative to it, direct scanning took 1.102 times as long, packed point tests 1.068, point memoization 1.405, obstacle counts 2.047 and eager word construction 3.622. A 32-flip gate gave 1.098 and a 256-slot cache 1.253. At MIT the small cache built 38,542 words, more than reset, because conflicts evicted useful entries. Forgoing validation entirely is unsafe even on the discrete problem: a stale shadow on MIT gave 837 false-clear calls among 500,494, including repeated calls. The shadow never influenced the search.

== Finer repairs do not resolve the discrepancy
P2 matched the derived cache at 16 KiB (values plus validity masks). Whole-word invalidation, per-bit invalidation and signed repair respectively built 838, 439 and 429 words on Freiburg; 5,385, 5,146 and 4,802 on MIT; and 574, 175 and 172 on IPBLab. Signed repair vs clearing took 2.093 vs 0.941 ms, 20.051 vs 21.022 ms and 1.023 vs 0.302 ms. The MIT ranges overlap. A separate IPBLab profile attributed 0.796 vs 0.040 ms to updates and 0.234 vs 0.235 ms to search. That profile includes cold initialization; it does not isolate steady-state update cost. The result motivated pricing validation explicitly.

#pagebreak()
= An offline price for keeping a word

== A trace identity
At epoch $t$ let $A_t$ contain each requested word once. Let $D_t$ contain words whose geometric dependencies intersect at least one changed cell since the preceding epoch. Suppose there is capacity for every word, a miss constructs the entire word, and invalidation is conservative. At each boundary choose either to forget everything or to keep all unaffected words. Let $S$ be the retained boundaries and $f_t$ the number of flipped occupancy cells. The first epoch starts empty. For two consecutive uses of a word at $i<j$, create one interval $(i,j]$ if the word is absent from all intervening dirty sets, including $D_j$. Keep multiplicity. Call this multiset $cal(I)$.

*Proposition 1.* With $B=sum_t |A_t|$ and a nonnegative charge $lambda$ per flipped cell on retained boundaries, the modeled cost in builds is
$ C(S) = B - sum_(I in cal(I)) bold(1){I subset.eq S} + lambda sum_(t in S) f_t . $
After a use the word is valid. At its next use a build is saved exactly when no dependency was touched and no boundary discarded it. There is no other way to restore it between consecutive uses. Summing this statement proves the identity. This model excludes conflict eviction, signed repairs and partial refresh. It does not price telemetry, controller execution, cold initialization or graph search.

== Exact segmentation and price monotonicity
Write $G(i,j)$ for the count of intervals with both use epochs in $[i,j]$. For epochs numbered from one, set $V(0)=0$. Decompose a schedule at the beginning of its last retained segment:
$ V(j) = max_(1 <= i <= j) [ V(i-1) + G(i,j) - lambda sum_(t=i+1)^j f_t ]. $
The optimum is $B-V(T)$. No saved interval crosses a discarded boundary. Conversely concatenating a best prefix and any retained suffix realizes the candidate. A two-dimensional cumulative sum gives all segment gains and the recursion takes quadratic time and memory in the number of epochs after interval construction.

Each containment indicator is supermodular: the gain from adding a boundary can only increase with the other retained boundaries. Thus optimal schedules are closed under union and intersection. For prices $a<b$, take greatest maximizers $X,Y$ of savings less charges respectively. Supermodularity and the nonnegative fees imply that the sum of objectives at $(X union Y, X inter Y)$ at prices $(a,b)$ is at least that at $(X,Y)$: the extra price term is $(b-a) sum_(t in Y without X) f_t$. Both must therefore still maximize. Maximality gives $Y subset.eq X$. Zero fees can give ties. The union of all optima has the earliest maximizing suffix start and, recursively, the greatest optimal prefix. The code uses that tie rule and checks nesting at the sampled prices.

#pagebreak()
= What an adjacent-use estimate misses

Let $a_t$ count clean intervals containing only boundary $t$. Call a longer interval a _bridge_: the word went unused for at least one complete epoch. Denote their count by $H$ and the number fully retained by $h(S)$. The adjacent hindsight rule $L$ keeps $t$ when $a_t >= lambda f_t$. It sees the current requests, so it is a diagnostic, not a runnable forecast. For a schedule $S$, let $M(S)$ sum $|a_t-lambda f_t|$ over boundaries on which $S$ disagrees with $L$. Let $S^*$ minimize total cost.

*Proposition 2.* The loss of arbitrary decisions can be bounded by the price of adjacent mistakes and the bridges they save or miss:
$ M(S) + h(L) - h(S) <= C(S) - C(S^*) <= M(S) + H - h(S). $
In particular $0 <= C(L)-C(S^*) <= H-h(L)$. Without bridges, adjacent mistakes account exactly for all regret.

*Proof.* Dropping all bridge rewards leaves an additive problem minimized by $L$; the excess over that minimum is precisely $M(S)$. The true minimum lies between this additive minimum minus $H$ and the feasible cost of $L$, which subtracts $h(L)$. Substitution gives the two inequalities. A boundary with adjacent benefit covering its charge can always be included in a greatest optimum. One whose charge exceeds the count of all intervals crossing it can never be worth keeping. Only boundaries between these tests require joint optimization.

== A sharp counterexample and a recorded near miss
Consider three epochs requesting the same $m$ clean words at epochs one and three and none at epoch two. Each boundary costs $epsilon>0$ for identical edits outside the words’ dependencies in both continuations. The adjacent rule drops both; keeping both saves $m-2 epsilon$ for $m>2 epsilon$. The loss approaches the bound $m$ as charges approach zero from above. At zero the rule retains ties. A continuation in which the third epoch requests none of these words instead makes retention wasteful. The same past therefore cannot guarantee a hindsight optimum on both continuations.

On MIT with unknown cells blocked, Dijkstra at window 98 made 56,541, 66,625, 70,508, 1 and 78,023 calls. A blocked start reduced demand to one call rather than an empty epoch. All 587 bridges spanned that interruption. At $lambda=1/64$ the adjacent rule cost 2,042.547 vs 1,464.875 for the optimum, losing 577.672 of a possible 587. This example was selected after examining outcomes. The causal history rule happened to reach the optimum here. The bound concerns the adjacent approximation, not an inevitable penalty for every online policy.

#pagebreak()
= How much is foresight worth?

For a fixed trace, keeping every boundary beats clearing on modeled cost exactly when total clean reuse exceeds the charge on all noninitial edits. For the three P1 A#sym.ast test sequences, the corresponding break-even prices are 0.119, 1.091 and 0.057 builds per flip. A global decision can still improve on the better fixed rule when there are intervals of high reuse interspersed with expensive updates. We quantify this headroom as one minus the ratio of the sum of per-window optima to the smaller of the two fixed site totals.

#image("planner_analysis/price.svg",width:100%)
#caption[*Figure 2 | Opportunity depends on validation price.* Eleven additional 64-record windows per site. Each point sums A#sym.ast costs before normalization. The horizontal axis shows seven discrete charges, equally spaced for legibility. The oracle knows future use. Prior uses the previous count, history scales it by past clean reuse. Negative values indicate losses. Lines are guides only.]

At unit price, P1 headroom was 0.33% on Freiburg, 22.83% on MIT and zero on IPBLab. On the longer Freiburg replay (611 plans), the best fixed cost was 40,119, the optimum 30,190 and history 30,195. On IPBLab (627 plans) the three tied at 10,760. Reducing the price to one quarter raised IPBLab headroom to 14.04%. These are model units. No hardware calibration entered the price grid.

== Most rewards were adjacent on these traces
Post hoc, we evaluated 230 window instances with both searches and seven charges each. These include reused records, changed mapping assumptions and reversed inputs. Of 3,220 combinations, 86 had a strict loss from using the adjacent rule (43 per solver). These are comparisons on a fixed suite, not independent samples. The 1,764 A#sym.ast bridges among 137,795 possible reuses include repeated conditions; only 118 span an epoch with at most two calls. The largest A#sym.ast loss, 230.25 builds on Intel development window 424 at price 1/4, involved no such short epoch. Interruption is one mechanism, not a complete explanation.

#pagebreak()
= From model units to measured time

== A causal controller on unused scans
P4 used 11 new 32-record windows each on Intel, Freiburg and IPBLab. The charge was fixed at one before timing. At boundary $t$, history keeps when the previous distinct word count times the estimated reusable fraction covers the charge. The fraction starts at one half. At the end of an epoch, give equal weight to the old estimate and the fraction of the previous words requested again without changes. P3 measures this even after a flush. P4 avoids paying to invalidate discarded words: after a flush it counts all adjacent repeats as potentially reusable. This optimistic update changes the predictor. Neither policy reads current requests before deciding.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Policy],[Freiburg (ms)],[IPBLab (ms)],[SENA (ms)],
[Simple reset],[6.047],[1.019],[2.965],
[Matched reset],[6.040],[1.004],[2.885],
[Matched retain],[6.233],[1.159],[2.852],
[Prior count],[6.018],[1.024],[—],
[History],[5.916],[1.013],[2.798])]
#caption[*Table 3 | Controller cost in fresh searches.* A#sym.ast medians of seven passes. First two columns are P4; SENA is P5. Matched arms maintain access counters. Simple reset omits per-key history. Each column compares strategies within the same run.]

History retained 19 of 264 boundaries in Freiburg and none of 264 in IPBLab. Its modeled costs were 9,766 and 3,337 against optima of 9,727 and 3,337. Its time ranges (5.686–6.874 and 0.995–1.075 ms) overlap those of simple reset (5.639–6.301 and 0.951–1.189 ms). P4 failed the requirement of at least 10% improvement over both matched fixed policies and simple reset with separated ranges on each evaluation site. The IPBLab history and reset arms made identical retention decisions. Their timing difference cannot reflect reuse.

== Validation on demand on an external recording
P5 compared epoch reset, invalidation pushed by edits and validation pulled by first subsequent use. SENA A#sym.ast built 12,333, 1,829 and 1,831 words respectively. Pull took 2.795 ms (2.751–3.083), vs 2.877 (2.834–2.959) for epoch and 2.865 (2.784–3.276) for push. Pull won nine of eleven window medians against each comparator but failed the 10% aggregate and separation criteria. Dijkstra pull took 258.066 vs 256.144 ms for epoch. Faster selective reuse remains possible; these contrasts do not establish it.

#pagebreak()
= A controlled interruption

After identifying the MIT example we froze a diagnostic on the already inspected SENA sequence. We removed requests at the seventh solve of each 13-solve window while preserving every map edit. Each solver starts from scratch, so omitting a call sequence cannot change a later query under this replay model. It would be invalid to assume this for an executing robot. We repeated the intervention after reversing the same twenty poses and scans inside each window and rebuilding the maps. Reversal preserves input membership but changes the planning tasks.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right),
[Order / solver],[Price],[Adjacent],[History],[Carry],[Keep],
[Forward A#sym.ast],[1/64],[785.50],[798.80],[0],[0],
[Reversed A#sym.ast],[1/64],[614.95],[635.03],[2.47],[2.47],
[Forward Dijkstra],[1/64],[7,928.50],[7,941.80],[0],[0],
[Reversed Dijkstra],[1/64],[8,340.48],[8,360.56],[0],[0],
[Forward A#sym.ast],[1/4],[488.75],[815.00],[63.25],[210.75],
[Forward A#sym.ast],[1],[122.00],[535.00],[206.00],[4,718.00],
[Forward A#sym.ast],[16],[0],[0],[0],[154,162.00])]
#caption[*Table 4 | Excess over the offline optimum with one skipped solve.* Values are sums of build equivalents over eleven windows. All four policies have zero loss without the skip in the first four rows. Other prices, unmodified baselines and reset are in `planner_analysis/skip_summary.csv`.]

Carry uses the most recent nonempty request set, leaves the estimate unchanged after an empty epoch, and measures clean overlap across all intervening changes on return. It does not know in advance which solve will be skipped. Ordinary history treats the empty set as zero demand. At 1/64 on forward A#sym.ast, adjacent and optimal costs began at 1,988.75. After the skip they were 2,748.25 and 1,962.75. Adjacent cost rose by 759.5; regret rose by 785.5, positive in all eleven windows. Of 810 bridges, adjacent missed 808 but saved 22.5 in charges, reaching 97.2% of the bound. Carry kept all 132 boundaries, duplicating always-keep. At a quarter charge it beat both fixed policies under the synthetic interruption. At unit price, carry still lost 206; at price 16 ordinary history and carry tied. Carry requires full change telemetry in this analysis. It was not timed as a deployable controller.

The intervention establishes a sensitivity to request gaps on fixed maps. Neither these edits nor the selected MIT event estimate how often real planners are interrupted. The original P5 reversal reversed the full sequence first, using scans 224 through 5 rather than 0 through 219. It shares 215 scans with forward and is not the matched reversal used here.

#pagebreak()
= Methods: observations and computation

== Observation model
The P1 inputs are the converted `train.json` records for Intel, Freiburg 079 and MIT CSAIL and IPBLab localization test sequence 1. These filenames refer to the data provider’s task, not model fitting here. We use the supplied planar `odom` fields and `pose_gt` respectively. For IPBLab we right-multiply the base pose by the planar portion of `b2l.txt` following the provider’s transformation convention. Pose availability may rely on offline processing. No synchronization to force, contact or robot commands is assumed.

SENA provides 225 scans and 224 intervening relative odometry actions. We compose local increments in the plane starting at the origin, rotate the 0.78 m forward sensor offset with the base, and read 361 directions over the recorded aperture from right to left. We ignore the 9,312 invalid returns among 81,225. The source filename describes a loop; accumulated odometry ends about 21.7 m from its start. No ground-truth loop closure is assumed. The first 220 records supply eleven consecutive windows.

== From a scan to a query stream
P1 uses twelve disjoint 20-record windows with starts evenly spaced over valid starts, rounded down. A fixed 256 by 256 raster at 5 cm spacing is centered at the eighth recorded base position. Rays longer than 5 cm clear rounded samples at one-cell intervals strictly below the smaller of the return range and 10 m. In-bounds endpoints below 10 m then mark occupied cells. Unknown cells default to traversable; this computational assumption can admit physically impossible paths. Maps accumulate within a window only. Start planning at the eighth record and stop on leaving the five-cell interior. The goal is the farthest in-bounds trajectory sample so far, including the current one, with ties resolved by first occurrence.

A closed digital disk of radius four cells contains 49 offsets. Centers within four cells of crossing the border are disallowed. Endpoints are tested first with short-circuit rejection. The Rust `pathfinding` library [9] then searches four unit-cost neighbors in left, right, up, down order with Manhattan distance for A#sym.ast. We change no queue or tie logic. Both searches are complete on this finite graph. They optimize grid distance, not physical motion. A separate verifier dilates the occupancy grid with the disk, checks every callback and independently computes shortest costs using SciPy’s sparse graph solver. The untimed Rust pass checks ordered requests, answers and complete paths against direct scanning. Timed passes check aggregate calls, successful solves and costs.

#pagebreak()
= Methods: memory and evaluation

== How edits change validity
Rows are packed into 32-bit words. For each group of 32 neighboring centers, we extract the nine relevant rows with a four-cell halo, OR shifted copies at the disk’s horizontal half-widths (0, 2, 3, 3, 4, 3, 3, 2, 0), and OR row results. Only legal centers are queried. For persistence a flipped cell marks every word whose reverse footprint could include it. Consequently no retained answer changes. Signed repair first clears validity at centers affected by removals and then writes known blocked bits for additions. An unknown requested bit causes a full word rebuild. This update order is required when insertions and removals overlap.

P5 uses one byte of epoch metadata per output word and 8 KiB of payload. Push marks affected words invalid; epoch accepts only this epoch’s tags. Pull additionally timestamps input blocks with four-cell horizontal expansion (2 KiB). On first use of an old word it checks nine timestamps. A later edit inside the rectangular dependency invalidates it. The rectangle contains the disk dependency so may overinvalidate but cannot miss a required change. Windows reset before byte wrap. Two supplementary offline bounds allow refresh only at requested epochs, either requiring whole-word or requested-bit agreement. They exclude partial repair and do not bound its build count.

== Timing and robustness
Windows start cold. Time includes allocation, applying supplied changes, cache operations, search, statistics and release on one Intel Core i9-14900HX host. It excludes constructing maps and change lists, I/O and exact trace comparison. We warmed each method once per window and cyclically rotated methods over nine P1 passes and seven P2, P4 and P5 passes. We sum windows within each pass then take the median and range; run order is not randomized and host load may vary. P1 and P2 can invalidate on initialization. P4 and P5 skip that work. We do not pool timings across builds. A fixed eighth-record goal reduced MIT A#sym.ast calls to 87,354; treating unknown as blocked rejected every Freiburg and IPBLab task at an endpoint and failed 12/71 at MIT. These are initialization and rejection stresses.

P3 starts 64-record windows 20 records after the first eleven P1 starts on Freiburg and IPBLab; P4 starts 32-record windows at offset 84 there and 20 on Intel. These blocks have disjoint indices but familiar sites. The three familiar P5 controls reuse eleven P1 windows per site. Prices were sampled at 0, 1/64, 1/16, 1/4, 1, 4 and 16. Protocol changes and exploratory analyses are separated in the repository.

#pagebreak()
= Discussion and reproducibility

The results identify two distinct limits on adaptive geometric memory. If clean uses are almost always adjacent, a perfect adjacent predictor already captures most modeled value. The remaining problem may be forecasting those requests cheaply. When the search distribution changes abruptly, intervals spanning a gap can dominate the loss. In either case, the cost of checking what can be reused can exceed that of building a word in a small, densely backed raster. An improvement in modeled cost does not measure an improvement in latency.

The optimization assumes a fixed query stream unaffected by timing. Search restarts, compact 2D masks and a single host restrict external validity. A controller that reuses search state, chooses goals under deadlines or acquires missing observations could induce a different stream. Paired runs with randomized policy assignment, onboard timing and synchronized observations would be needed to estimate closed-loop effects. The logged trajectories contain neither the next observations under alternative paths nor their contact outcomes. Predicting such outcomes from the same grids would add a simulator assumption, not a physical measurement.

== Data and code availability
The accompanying repository contains the protocol, locked Rust dependencies, source locators and hashes, Python verification, per-window measurements, controls and figure sources. The provider files must be acquired separately under their terms. No newly recorded human or animal data were used. Independent computational checks were performed by separate automated reviewers, not by a journal or independent laboratory. This draft has no assigned human authorship, funding or competing-interest declarations.

== References and primary software sources
#set text(size:9.6pt)
#let ref(n,body) = block(below:5pt)[#text(fill:sea,weight:"bold")[#n.] #body]
#ref(1)[Koenig, S. & Likhachev, M. D#sym.ast Lite. AAAI (2002). Author manuscript: idm-lab.org/bib/abstracts/papers/aaai02b.pdf.]
#ref(2)[Lim, J., Srinivasa, S. & Tsiotras, P. Lazy Lifelong Planning for Efficient Replanning in Graphs with Expensive Edge Evaluation. arXiv:2105.12076 (2021).]
#ref(3)[Lau, B., Sprunk, C. & Burgard, W. Efficient grid-based spatial representations for robot navigation in dynamic environments. Robotics and Autonomous Systems (2013). doi:10.1016/j.robot.2012.08.010.]
#ref(4)[ROS Navigation. Navigation2 inflation layer. `nav2_costmap_2d/plugins/inflation_layer.cpp`, revision `098196f87958` (software).]
#ref(5)[Picard, J.-C. Maximal closure of a graph and applications to combinatorial problems. Management Science (1976). doi:10.1287/mnsc.22.11.1268.]
#ref(6)[Topkis, D. M. Minimizing a submodular function on a lattice. Operations Research (1978). doi:10.1287/opre.26.2.305.]
#ref(7)[Kuang, H. et al. IR-MCL: Implicit Representation-Based Online Global Localization. IEEE Robotics and Automation Letters (2023). doi:10.1109/LRA.2023.3239318. Data guide and sensor model at PRBonn/ir-mcl, revision `aab8c91b37e5`.]
#ref(8)[MRPT project. SENA Telecom Faculty one-loop rawlog and serialization sources, MRPT/mrpt, revision `45f302f26b17`. Exact file locator in `planner_external.py`.]
#ref(9)[Rust pathfinding library, version 4.14.0. Directed A#sym.ast and Dijkstra implementations. Dependency source and checksum in `planner/Cargo.lock`.]
