#set document(title: "When a spatial witness saves a depth read", author: "Research draft")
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
#text(9pt,fill:sea,weight:"bold")[ORIGINAL RESEARCH  /  NOT PEER REVIEWED]
#v(4mm)
#text(25pt,fill:navy,weight:"bold")[When a spatial witness saves a depth read]

#text(14pt,fill:sea)[Exact decisions on sampled rays and their limits in physical action]
#v(3mm)
== Abstract
Can a robot discard local geometry without losing its next decision? We examine a small part of this question. A probe is clear if every depth sample in its footprint is beyond a specified reach. A coarse minimum can certify clearance but its location may be outside the footprint. We spend slack bits in a fixed 64-bit tile index on the location of an actual minimizer. For matched bounds and traversal order, finer localization cannot increase archive reads and can only help on stopped probes.

On 51,200 probes across 50 measured maps, adaptive locations reduced near-surface reads by 55.0% and 63.4% relative to minima alone, yet lost to a fixed precision code on ETH3D. On 96 previously unused UR10e views, exact minima saved 236 reads against logarithmic ten-bit depths near the surface but lost 48 under independent reaches. A short-range ten-bit code reversed the near result on UR10e but not on 67 official Toyota HSR test frames. We derive the exact expected read count as a function of the threshold distribution. Integrating over identical footprints preserves the reversal. In simulation, reusing summaries helped on repeated goals but exhausted the budget on dispersed ones. Archival robot outcomes test associations, not the effect of a new sensing policy. The result concerns exact retrieval from sampled grids, without a claim of speedup, contact prediction or physical safety.

== Why distinguish retrieval from sensing?
A stored view and an unobserved surface demand different remedies. Reading an old depth patch can resolve an ambiguity about where a recorded obstacle was. It cannot recover a wire that fell between sensing rays. We separate three questions: which archive requests can be skipped, what happens when the index is stale, and when should an agent spend finite new observations on local geometry?

The distinction also limits the term “world model”. The system here stores spatial evidence, predicts whether a candidate descent will be blocked, checks a local patch if needed, executes a selected action in simulation and reuses or revises information. It does not learn latent dynamics, reconstruct a room, or infer the shape of unseen surfaces.

#caption[*Evidence levels.* The new archive tests use robot records collected by others. Query outcomes are computed, wrench associations are retrospective, and policy interventions occur only in simulation. The initial and robot protocols are local analysis plans. Other extensions are exploratory.]
#pagebreak()
= What a tile can prove
Let $D(p)$ be an integer camera-axis depth in millimetres on the sampled grid. Zero denotes an unknown return and forces a stop. A query specifies a digital disc $F$ and reach $t$ with $1 <= t < 32767$. The reference returns clear precisely when
$ min_(p in F) D(p) > t . $
Under perspective projection the rays define a truncated viewing cone, not a rigid manipulator. Partition a 16 by 16 tile into four 8 by 8 cells. For each cell $C$, store bounds $l_C <= m_C <= u_C$ on its minimum and a region $W_C subset.eq C$ containing at least one pixel attaining $m_C$. Without location information, $W_C = C$.

*Decision rule.* Inspect only tiles touching the footprint. If $u_C <= t$ and $W_C subset.eq F$ for some cell, stop. Otherwise ignore cells disjoint from $F$ or with $l_C > t$. Read one full tile at a time for the remaining cells, stopping at the first blocking sample in the footprint. Rank tiles by the smallest overlapping lower bound, then by distance and raster order. With no remaining tiles, return clear. An exhausted read budget yields an unresolved decision, never a default clearance.

== Proposition 1. A one-sided reduction
Fix the partition, bounds and traversal order. Replacing a witness region with a nested region that still contains an actual minimizer cannot increase reads. If the original and revised costs are $R$ and $R'$, and $E$ denotes a new stop certificate where none existed, then
$ R - R' = R dot bold(1)_E . $
*Proof.* A contained old region remains contained after refinement. The new test is sound because at least one pixel in the footprint has value no greater than the reach. If neither index certifies a stop, both have identical lower bounds, unresolved tiles and traversal, hence identical observed prefixes. On $E$ the new cost is zero. A clear query cannot satisfy $E$. This proves the identity, including ties. The same argument implies that, conditional on a truly clear probe, the whole read distribution is unchanged. #h(1fr) $square$

== How many bits buy a location?
For a family of $M$ different four-minimum tuples, suppose every tuple supports an independently chosen unique minimizer in each cell. Encoding the tuple and localizing each minimizer to one of $2^b$ disjoint equal regions requires $M dot 2^(4b) <= 2^64$ by counting distinguishable messages. For four minima independently drawn from 0 through 32,766, the worst-case common guarantee is at most one bit per cell. Four 15-bit values with a half-cell bit each achieve it. Extra precision needs structure or a price in depth accuracy. This bound concerns these explicit output requirements, not arbitrary decision codes.
#pagebreak()
= An index that preserves the lower bound
*Adaptive.* For four exact minima, select the first smallest as anchor. Encode one mode bit, two anchor bits, four width bits, the 15-bit minimum and three unsigned residuals in cyclic order. With range $s$ and $w = ceil(log_2 (1+s))$, the header and depths take $22+3w$ bits. For $w <= 13$, assign each minimizer the first
$ b = min(6, floor((42-3w)/4)) $
bits of its Morton position in an 8 by 8 cell, most significant row bit first, alternating rows and columns. A prefix specifies a rectangle. Use the first minimizer in raster order. With larger ranges store the four raw depths with no position bits. No side array or per-scene codebook is used. This does not optimize the worst-case guarantee of one bit.

*Zero-aware revision.* Zero marks a hole, so the range across a missing boundary can be large. We reserve width tag 14 and replace the two anchor bits plus two more bits with a four-bit zero mask. With $k$ nonzero minima, store $15k$ literal bits and $6(4-k)$ bits for exact zero locations. Divide remaining bits equally among positive minima, capped at six per cell. Use this mode only if no prefix shortens. For $k=3$, there are $64-9-45-6=4$ bits left after the zero location, enough for one bit per remaining cell. The mode can accelerate stopping on missing measurements. It does not fill holes.

== Comparison and estimation
Every indexed method stores eight bytes per tile. The shared archive uses 512 bytes per tile. `min4` uses four 16-bit minima. `half` gives each minimum 15 bits plus its row-half indicator. `point10` uses ten bits per depth and six per location; `point12` uses twelve and four. `split8` and `split16` store eight or sixteen lower and upper interval codes without positions. Cells are 8 by 4 or 4 by 4 respectively. For $B$ bits use bin edges zero followed by $2^B$ floored, geometrically spaced values from 1 through 32,768. Repeated edges waste codes. The upper bound is the next edge minus one. Empty bins are skipped. These fixed grids are not optimized quantizers.

We used the left views of 23 perfect Middlebury pairs \[4\] and 27 ETH3D training pairs \[5\]. We convert disparity to axial depth using the supplied focal length, offset and baseline. Non-finite disparity and nonpositive adjusted disparity become zero. We floor millimetres, saturate at 32,767 and crop the right and bottom edges to whole tiles. Each view contributes 512 probes per split. Centres are uniform conditional on a radius of 5, 11, 23 or 47 pixels, equally frequent. Near reaches deviate by 0.5–12% from the centre depth, signs balanced, using 2 m for missing centres. Independent reaches are log-uniform between 0.4 and 8 m. Only the query and the stored code inform traversal.

#caption[We average within each acquisition family, then weight families equally. We pool the two Sword views and group ETH3D names before the final underscore. Intervals use paired percentile resampling of 22 and 7 families, respectively, with 10,000 draws. These are descriptive, especially with seven families. No inference treats pixels as independent.]
#pagebreak()
= Archive results
#image("expanded/reads.svg",width:100%)
#caption[*Figure 1.* Mean cold fine-tile requests per action, with family bootstrap intervals. Each row consumes 64 index bits per tile. “Independent” denotes reach selection independent of centre depth. `zeros`, `half` and `point12` are follow-up comparisons.]

*ETH3D is dominated by missing data.* Only 1,030 of 13,824 near probes were clear. A total of 11,501 included missing returns, which force a stop by convention.

*First hypothesis supported.* On near probes, the mean fell from 0.2066 to 0.0930 on Middlebury and from 0.2608 to 0.0956 on ETH3D. Paired changes were −0.1136 \[−0.1189, −0.1079\] and −0.1652 \[−0.1831, −0.1456\]. All families favoured the adaptive index. The local unindexed traversal required 5.111 and 1.489 tiles. The two more densely partitioned codes required 0.703 and 4.068 on Middlebury, 0.264 and 0.455 on ETH3D. Distance ordering changed adaptive means by less than 0.001. All 563,200 comparisons matched the dense test: the six methods in Fig. 1, two denser partitions, local traversal and two alternative orderings on the same 51,200 probes.

*Second hypothesis rejected.* On ETH3D near probes, `point10` required 0.0732, beating the adaptive code in all seven families. It also won on both independent-reach splits. The zero-aware revision required 0.0685 and 0.0649 on near probes, but still lost narrowly to `point10` on ETH3D independent reaches (0.0772 versus 0.0765). This revision used the first results. It is not a fresh confirmation.

*What was saved?* Including eight logical bytes for each touched tile index, expected near payload fell from 224.8 to 166.6 bytes and from 252.1 to 167.5. The adaptive index resolved 92.45% and 91.74% without a fine read, compared with 81.21% and 75.35%. With a one-read cap, the four rates exceed 98.5%. Reads on every clear probe were identical. Missing samples occurred in 3,829 of 11,776 Middlebury and 11,501 of 13,824 ETH3D near footprints. Excluding these, mean reads for observed stops still fell from 0.326 to 0.057 and 0.464 to 0.159, weighting probes equally. These are cold logical payloads. The index requires a full initial scan and adds 1.5625% to the retained depth bytes. No cache-line traffic, energy or latency improvement follows.
#pagebreak()
= Failure under motion and undersampling
== A one-frame substitution
In 595 timestamp-sorted frames of TUM RGB-D fr1/desk \[6\], each with 64 new near queries, fresh `min4`, `point10`, adaptive and zero-aware codes requested 10,004, 4,941, 4,394 and 3,978 fine tiles. All six tested fresh indices matched all 38,080 decisions, 7,185 of which were clear. With a previous-frame zero-aware index and *current* archive, the 594 adjacent pairs produced 430 false clearances and 640 false stops in 38,016 decisions. The unregistered camera moved. This sequence is one test unit. We test registration separately on page 7.

== What no archive can resolve
Consider two scenes producing identical samples at every ray. Place a thin vertical obstacle between rays in just one scene, inside the tool's sweep. Any algorithm that sees only this archive must give the same answer in both scenes. Under an equal prior its error is at least one half for a forced binary decision. Abstention or additional observations change the problem. Index precision cannot fix this ambiguity.

We tested vertical cylinder descents on a 512 mm square workspace. An orthographic 4 mm grid observes the upper envelope of 36 axis-aligned boxes with centres uniform in \[20,492\] mm per axis, half-extents in \[4,31\] mm, heights in \[45,205\] mm. In paired thin layouts twelve boxes have width 0.9 mm. Each of 256 seeds generates four new layouts and five ordered goals per layout. The radius is uniform over 4 to 10 grid steps, fixed per seed. A 1 m/s prismatic descent stops at first contact or 80 mm above the base. MuJoCo \[7\] uses a 2 ms step and no gravity. An independent analytic disc–rectangle test agreed on every executed action. Boxes are static and can overlap; these are collision fixtures rather than manipulable clutter.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
  [Policy],[Regular],[Thin],[New rays per thin layout],
  [Coarse only],[53 / 910],[184 / 981],[0],
  [Add 8 mm margin],[0 / 815],[144 / 934],[0],
  [Margin after contact],[47 / 901],[175 / 964],[0],
  [Local 2 mm],[0 / 874],[106 / 959],[1,204],
  [Local 0.5 mm],[0 / 886],[0 / 930],[16,468])]
#caption[*Table 1.* Contacts / executions in 1,024 tasks per geometry regime, not independent trials. The feedback arm keeps an 8 mm margin after any contact in the four-layout sequence. Rescans are exploratory additions. A new local depth patch tests the candidate with a radial allowance of $sqrt(2)$ grid steps. If blocked, the policy tries the next candidate.]
#pagebreak()
= Reusing local geometry under a hard cap
We generated 64 new static thin layouts. Each had eight tasks with five ordered candidates, either jittered within four coarse pixels of repeated sites or drawn independently. A shared 16,384-ray prescan rules out observed blockers. The per-layout budget is 65,536 further rays. Uniform spends it immediately at 2 mm. Local policies request 16 by 16 tiles at 0.5 mm until the disc test with two extra grid steps resolves, then execute the first admissible action. If the next required observation exceeds the cap, the agent abstains on that task. A 1,048,576-ray uncapped reference uses the same fine test. All completed local decisions matched it on the corresponding candidate.

#image("expanded/boards.svg",width:100%)
#caption[*Figure 2.* Successful descents are numbered. Orange marks contacts. Grey marks abstentions. Summary retains the zero-aware code and rescans an ambiguous patch. Full cache checks stored samples first. Both see the same candidate order. The uncapped reference is outside the budget.]

Compared with forgetting, summary reuse increased completion by 32.8 percentage points \[26.8, 38.9\] for clustered and 4.3 \[2.9, 5.9\] for dispersed goals. Paired intervals resample 64 layouts. Against uniform, the respective differences were 1.4 \[−2.7, 5.7\] and −27.9 \[−33.4, −22.7\]. The eager sensor had 21 and 39 contacts. The summary controller had none in these fixtures but exhausted its budget on 21 and 191 tasks. The full cache completed 434 and 283 descents, versus 432 and 283. In the clustered condition it retained a mean 72,688 bytes of payload compared with 1,136.25 bytes for summaries. These values exclude the common prescan, addressing, Python object overhead and scratch buffers.

*A boundary, not a general safety result.* If both dimensions of a static rectangle are at least the fine pitch, every point of it lies within one pitch per axis of a sampled point still inside that rectangle. A disc expanded by two steps includes such a witness for any true contact. This explains why the chosen fine pitch succeeds under noiseless registration. A thinner obstacle, sensing error, tilt or a changed scene breaks the argument. We have no evidence that a physical instrument can supply these samples at this cost.
#pagebreak()
= New controls after independent critique
== Motion compensation
On the same 38,016 decisions with 7,172 clear references, we compared four one-frame lag conditions. The query generator uses the current centre depth. Given that query, the last two predictors do not access the current archive. The first two read current fine patches only when their old index requests one.

#align(center)[#tab(columns:(auto,auto,auto),align:(left,right,right),
  [Evidence],[False clear],[False stop],
  [Old minima, current patches],[452],[336],
  [Old zero-aware, current patches],[430],[640],
  [Old raster only],[814],[892],
  [Old raster reprojected],[266],[3,510])]
#caption[*Table 2.* The reprojection uses the dataset camera poses interpolated at depth timestamps by linear translation and spherical rotation. In registered fr1 coordinates we use focal lengths 517.3 and 516.5 pixels, principal point (318.6, 255.3), nearest-pixel splatting and a z-buffer. Uncovered pixels are unknown. Lower false clearance thus comes with more false stops. Pose input is privileged, and this is not a matched-cost planner.]

*Transfer after code selection.* The first 50 maps informed `zeros`. TUM desk did not. We subsequently fixed two further sequences and sampled every tenth frame in time order. On fr1/plant (7,296 probes), `zeros` used 831 fine reads, versus 1,000 for `point10` and 1,002 for adaptive. On fr3/cabinet (7,232 probes) counts were 881, 1,197 and 939 respectively. Five fresh codes agreed with the raster on both sequences. These two cases do not establish population-level superiority.

== A same-pitch window and two failure regimes
A single 256 by 256 local scan at 0.5 mm around the first requested goal, clipped to the workspace, completed 211 clustered and 64 dispersed tasks. Candidates outside this window were rejected. The original full-cache order completed 432 and 282. Figure 2 uses a stronger full-cache order added after inspection. It checks all observed tiles first.

We repeated the paired tasks with two changes, one at a time. Slivers were 0.20 mm wide, below the fine pitch. For bias, we displaced each observed top horizontally by $1.5+0.02h$ mm for height $h$ in mm, leaving physical fixtures fixed. This is a systematic misregistration, not a calibrated noise model.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
  [Condition],[Summary],[Uniform],[Uncapped],
  [Slivers, clustered],[407 / 35],[403 / 57],[424 / 43],
  [Slivers, dispersed],[267 / 25],[418 / 63],[434 / 42],
  [Bias, clustered],[424 / 12],[426 / 29],[438 / 13],
  [Bias, dispersed],[271 / 15],[427 / 49],[443 / 25])]
#caption[*Table 3.* Successes / contacts out of 512 tasks per row. Remaining tasks were not executed. The uncapped full raster also fails. Contact totals cannot be compared without accounting for the number of executed actions.]
#pagebreak()
= How budget changes the comparison
Under the same paired designs we varied the extra sample cap over six square grids. The uniform policy used the entire budget. Fine tiles retained their 0.5 mm pitch. Each entry is successful executions out of 512. Uniform contacts are listed separately. The other arms had no contacts under these ideal conditions.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right),
  [Budget],[Forget],[Summary],[Cache],[Uniform],[Contacts],
  [Clustered],[],[],[],[],[],
  [65,536],[264],[432],[434],[425],[21],
  [147,456],[416],[453],[453],[429],[16],
  [262,144],[451],[453],[453],[446],[3],
  [409,600],[453],[453],[453],[450],[0],
  [589,824],[453],[453],[453],[450],[0],
  [1,048,576],[453],[453],[453],[453],[0],
  [Dispersed],[],[],[],[],[],
  [65,536],[261],[283],[283],[426],[39],
  [147,456],[427],[440],[440],[442],[25],
  [262,144],[460],[461],[461],[454],[4],
  [409,600],[461],[461],[461],[457],[0],
  [589,824],[461],[461],[461],[460],[0],
  [1,048,576],[461],[461],[461],[461],[0])]
#caption[*Table 4.* Within these layouts, dispersed goals penalize selective sampling most at the smallest cap. At the maximum cap the policies agree on total successful executions. Cap is not consumption. Actual cumulative samples are in `sweep.csv`.]

== What is a contact worth?
For a policy completing $S$ tasks and causing $H$ contacts, define utility $S-lambda H$ relative to zero for abstaining. In the dispersed, smallest-cap setting, the summary policy exceeds the uniform policy only for $lambda > 143/39 approx 3.67$. This retrospective break-even value is not a recommended loss for robots. In particular, an application imposing a hard contact constraint cannot select a policy from average success alone.

== Cost of building the index
For $T$ tiles a one-pass index build needs at least $512T$ input bytes plus $8T$ output bytes if the raw archive already exists, no compression and no reuse. At 100% fusion with acquisition the additional payload can instead be just the index write. Both exact minima and the adaptive code read the same inputs. Finding a minimizer and packing residuals add computation. A query with $A$ touched tiles and $R$ fine reads costs $8A+512R$ logical bytes. Against an unindexed traversal taking $L$ reads, the separate build can only amortize if $512(L-R)-8A$ is positive on average and cumulative savings cover the build. Rescanning every incoming frame for one query may therefore erase the benefit entirely.
#pagebreak()
= Can the agent choose its sensing policy?
We used the previous 64 layouts to fit a single threshold for a batch of eight tasks. This exploratory experiment assumes the candidate sites of the entire batch are known before sensing. For each task take the first candidate not vetoed by the coarse scan, omitting tasks without one. Let $rho$ be the number of distinct fine tiles in these footprints divided by the total number of footprint tiles counted with repetitions. Use zero for an empty batch. This feature needs coordinates and coarse evidence only.

Choose summary reuse for $rho <= tau$, uniform scanning otherwise. Among observed training fractions and the endpoints 0 and 1, choose the smallest threshold maximizing total successes minus contacts on clustered and dispersed workloads. The fitted threshold was 0.4635. This cost function assigns +1 to completing the task, −1 to contact and 0 to abstaining. All methods have the same additional 65,536-sample cap. We compute paired potential outcomes and separately execute the selected policy alone, checking equality of all eight action records.

== Test on 128 new layouts
Each layout supplies three batches: repeated sites with jitter, independent candidate lists, and an intermediate case reusing the first list with jitter on four tasks. We also test the intermediate pattern with 0.20 mm slivers. Each row contains 1,024 tasks. The final column counts the batches assigned to summary reuse out of 128.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
  [Workload],[Summary],[Uniform],[Routed],[Reuse],
  [Clustered],[876 / 0],[841 / 83],[874 / 11],[108],
  [Mixed],[743 / 0],[844 / 79],[837 / 72],[6],
  [Dispersed],[571 / 0],[833 / 114],[833 / 114],[0],
  [Mixed, slivers],[695 / 64],[801 / 147],[799 / 139],[6])]
#caption[*Table 5.* Successes / contacts. The first three rows use the nominal thin fixtures. Costs were selected before these seeds were scored, after the first board experiment. No policies were fit to real robot outcomes.]

Across the three nominal regimes, routed sensing completed 2,544 tasks with 197 contacts. Uniform sensing completed 2,518 with 276. A paired bootstrap over 128 layout IDs, retaining the three workloads together, gives a completion difference of +0.85 percentage points \[−0.33, 2.08\], and a contact difference of −2.57 points \[−4.00, −1.40\]. The utility difference per task was +0.034 \[0.012, 0.060\] versus uniform and +0.051 \[0.019, 0.084\] versus summary.

Summary alone completed 2,190 tasks without contact in these nominal fixtures. Holding the fitted policy fixed, its utility advantage over summary changes sign above a penalty of $354/197 approx 1.80$. The mixed sliver condition alone produced 139 routed contacts. The router is a proof of concept for resource selection given known demand, not a general or safe controller.

*Matched clearance.* Two extra grid steps correspond to a 4 mm uniform and 1 mm local allowance at the smallest cap. Thus the budget sweep changes both pitch and physical allowance. Holding routing choices fixed, a common 1 mm allowance gave 2,596 completions and 203 contacts versus 2,586 and 283 for uniform. Utility gain fell to 0.029 \[0.008, 0.054\]. This sensitivity analysis followed critique.
#pagebreak()
= Transfer to a robot’s recorded view
The first experiments motivated a narrower hypothesis. Does the zero-aware code outperform `point10` for other cameras and query laws? We froze the primary comparison and trial sets locally (`ROBOT_PROTOCOL.md`, commit `2eecbd0`) before scoring the new test outcomes. This was not a public registration. The GraspNet example was a file-format pilot only. We do not use ground-truth poses or outcomes to choose queries.

We took the single estimation depth from each of 96 UR10e trials collected by Consoli et al. \[13\]. A wrist-mounted D435 observed eight objects under two registration methods, two displacement regimes and three repeats. Round positive finite metres to millimetres, saturate at 32,767 and map invalid values to zero. Each map gets 128 probes of each kind with balanced radii. Near thresholds use the recorded centre for construction only. Independent thresholds are log-uniform from 400 to 8,000 before flooring. Both are artificial; neither reconstructs an executed gripper trajectory.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right,right),
  [Workload],[Min],[Half],[Adaptive],[Point10],[Point12],[Zeros],
  [Near],[2,853],[2,500],[1,176],[1,352],[1,239],[1,116],
  [Independent],[3,047],[2,671],[587],[491],[719],[539],
  [Mask, near],[3,199],[2,866],[1,482],[1,419],[1,446],[1,314],
  [Mask, independent],[3,072],[2,714],[680],[434],[676],[535])]
#caption[*Table 6.* Fine tile requests per 12,288 probes. Min is `min4`. Each method uses eight index bytes per touched tile. All decisions matched direct pixels. At a zero-read cap, unresolved queries abstain. The last two rows are exploratory: sample centres with replacement inside the recorded eroded selection mask, retaining full discs. Masks were already available; their acquisition and inference are not free.]

Across image-wide centres, `zeros` minus `point10` was −0.0192 reads per near query \[−0.0234, −0.0156\] but +0.00391 \[0.00293, 0.00505\] for independent reach. Paired 95% percentile intervals resample eight objects, retaining all conditions (10,000 draws; seed 4578539). These intervals describe object variation in one setup. They do not account for choosing this family of methods. Index-inclusive logical bytes for near probes were 2,031,272 versus 2,152,104.

*Where savings arise.* On 3,172 clear near probes the difference was −270 reads. On 3,509 observed stops it was −41; on 5,607 footprints with holes it was +75. Independent probes gave −8, +39 and +17 respectively. Clear queries can benefit here because depth bounds differ, unlike Proposition 1. Only 154 independent probes were clear. In the masked independent condition none was clear. Thus a lower read count can accompany a workload with almost no admissible queries.
#pagebreak()
= Why the ordering reverses
== Proposition 2. Each tile has one interval of demand
Fix a recorded grid and footprint. Sort all overlapping tiles by the minimum overlapping cell lower bound $L_i$, then distance and raster order as before. Let $M_i$ be the true minimum inside the footprint on tile $i$. Write $C$ for the smallest cell upper bound with its witness wholly inside the footprint, or infinity if none. Define $B_i = min(C, min_(j<i) M_j)$ with the same convention. Under unlimited fallback, the cost at integer reach $t$ obeys
$ R(t) = sum_i bold(1)\{L_i <= t < B_i\}, quad E R = sum_i [G(B_i)-G(L_i)]_+ , $
where $G(k)=Pr(T<k)$ for reach $T$ conditional on this footprint.

*Proof.* A tile qualifies exactly when $L_i <= t$. A global certificate excludes every read at $t >= C$. An earlier tile that really blocks at $t$ must qualify since $L_j <= M_j$. Thus the scan reaches a qualifying tile exactly when all earlier true minima exceed $t$ and there is no certificate. Taking expectations gives the second identity. Computing the intervals is an offline analysis using the original grid, not information available to a planner. #h(1fr) $square$

== Fixed footprints, varying only the reach law
After inspecting Table 6, we integrated both laws on each near footprint. Near integration uses equal probability on the two signs and uniform fractional offsets within each sign. We checked the formula against traversal for the sampled reaches and exhaustively on six fixtures at every admissible integer reach for both codes. A virtual 84-bit reference uses exact 15-bit minima and six-bit positions in every cell. Against that reference, `zeros` pays for location uncertainty; `point10` changes depth bounds and sometimes traversal order. The latter difference need not be a penalty on every query.

#image("robot_results/mixture.svg",width:100%)
#caption[*Figure 3.* Expected `zeros` minus `point10` reads. Negative values favour exact minima. With a fraction $p$ of near queries, the contrast is $p Delta_n+(1-p)Delta_i$. Its zero is 17.9% \[12.2, 23.9\] for image-wide centres and 43.5% \[29.7, 67.2\] for mask centres. Shading shows the paired object bootstrap interval for this crossing, not a confidence band for the line. All 10,000 resamples had an interior crossing in each analysis.]

Per thousand image-wide probes, location cost was 8.78 near and 5.17 independent. The corresponding depth and ordering differences were 27.30 and 1.12. The same direction held in all eight objects. The crossing depends on the particular grids, locations and reach distributions. It is not a sensor setting.
#pagebreak()
= Quantization changes the conclusion
An independent reviewer challenged the lower limit of the near offsets. We repeated the 12,288 image-wide probes with the same seed, locations, signs, radii and uniform variates. We changed only the lower limit of the magnitude, keeping the upper limit at 12%. The 11,670 nonzero centre pixels had a median depth of 364 mm and a median `point10` bin width of 4 mm. A 0.5% lower limit corresponds to 1.82 mm at the median; 2% corresponds to 7.28 mm before flooring. These are recorded values. We have no repeated metrology measurement of the camera noise.

#image("robot_results/offset.svg",width:100%)
#caption[*Figure 4.* Exploratory sensitivity after review. Extra reads for `zeros` relative to two ten-bit encodings. Markers are observed totals divided by query count and scaled. Lines connect sampled settings. The dotted line is the locked offset floor. All methods matched the original grid. The short-range code was chosen after inspecting UR10e.]

*Two reversals.* Against the logarithmic code the difference changed from −236 reads at 0.5% to −41 at 1.5%, +4 at 1.75%, +43 at 2% and +97 at 4%. Bracketing the first sampled sign change corresponds to about 5.46–6.37 mm at the median centre, not a universal threshold. Each setup has its own distribution of true footprint minima.

The second comparator stores six location bits and ten bits for the smaller of the cell minimum and 1,023. The last bin covers 1,023–32,767, with exact fallback. At the original near setting it needed 1,036 reads versus 1,116 for `zeros` and 1,352 for `point10`. On independent queries it needed 488 versus 539 and 491. It can be wasteful at longer range. The comparisons isolate a trade between depth precision and location, not a universal merit of coding holes.

== Does a choice learned on other cameras transfer?
We averaged the two family-weighted contrasts from Middlebury and ETH3D with equal corpus weights. A linear mixture selects `zeros` at all 101 near shares from 0 to 1 in 0.01 steps. On the integrated UR10e curves this disagreed with the lower-cost code at 18 shares on the image and 44 within the selected masks. Average excess over the better code at each share was 0.38 and 1.42 reads per thousand probes. These are deterministic sensitivity points, not 101 independent experiments. This transfer diagnostic was added after seeing UR10e.
#pagebreak()
= What the executed trials can establish
== Outcome denominators matter
The UR10e folders contain 285 CSV rows but 96 final trial records. Repeated rows agree on the endpoint fields. Of 96 trials, 30 lack a feasible grasp, 31 failed suction and nine failed during retreat. The archive overview counts 35 completions (25 PPF, 10 GMCNet). The stricter `placement_success` field is true in 26 (18 PPF, 8 GMCNet). We use the latter criterion. Only 66 trials have grasp outcomes. No-feasible cases count as non-completion but never as failed physical grasps.

As a diagnostic, the fraction of missing pixels produced an AUROC of 0.458 for non-completion across all runs and 0.493 among the 66 attempts. Object bootstrap intervals were \[0.338, 0.563\] and \[0.382, 0.605\]. A binary registration-method indicator gave 0.632 and 0.571, with direction suggested by published totals. The balanced PPF minus GMCNet placement contrast was +20.8 percentage points \[6.25, 33.33\] by paired object resampling. The 4D counts were 10/24 versus 5/24; 6D, 8/24 versus 3/24. Balance does not establish randomized order. This is a comparison of logged methods, not a contrast of sensing policies.

== Does a stronger force transient signal failure?
On CRIA microwave episodes 1–150 \[14\], we averaged valid 120 Hz wrench samples in each 30 Hz control step. All 80,554 steps had valid readings and timestamps increased within each trial. We excluded pilot episode 0. Scores are the maximum Euclidean step in force, the analogous torque step, step count and force restricted to the first 30 steps. Higher always indicates the hypothesized adverse outcome. Intervals resample positive and negative episodes separately with shared weights for contrasts (10,000 draws, seed 4578539, no multiplicity correction).

#align(center)[#tab(columns:(auto,auto,auto,auto,auto),align:(left,right,right,right,right),
 [Endpoint],[Force],[Torque],[Length],[First 30],
 [Failure (76/150)],[0.104],[0.277],[0.529],[0.423],
 [Any anomaly (78/150)],[0.120],[0.296],[0.538],[0.420])]
#caption[*Table 7.* Retrospective AUROC. The paired force minus duration difference was −0.425. Trial intervals are archived as diagnostics only because collection dependence is unknown. Two successful trials contained anomalies. These are neither collision labels nor a test of the MAIA model.]

*Exploratory audit.* Successes had larger median peaks (11.31 versus 5.85) and later median relative peak times (0.91 versus 0.66). Only 48 of 78 anomalous episodes peaked before the first anomaly. Source-specific force AUROCs were 0.165 and 0.002. Earlier episode ID perfectly classified failures within both sources. Start time alone yielded 0.865 in source 0. Neither is a model feature. Trial resampling does not account for collection blocks. Reversing the score after inspection would conceal the failure of the original direction.
#pagebreak()
= A second camera and a different task
We retained the official Toyota HSR split \[16\]. The 48 training and six validation trials served as diagnostics. We fit no parameters to HSR. All 67 test placements were included. The three published checksums matched. Across 49,814 frames the RGB, rendered-body and depth file numbers matched within each trial, with equally many wrench rows and 4 by 4 camera matrices. We found no separate camera intrinsics or clock traces to validate metric registration or sub-frame alignment. We used the first stored depth per test trial, with the same digital conventions and numeric thresholds. Common units of physical reach across cameras are not assumed.

#align(center)[#tab(columns:(auto,auto,auto,auto,auto,auto,auto),align:(left,right,right,right,right,right,right),
 [Reach],[Min],[Half],[Adaptive],[Point10],[Point12],[Zeros],
 [Near],[2,268],[2,050],[726],[834],[832],[675],
 [Independent],[2,128],[1,871],[402],[346],[467],[353])]
#caption[*Table 8.* Reads for 8,576 probes per row. The six locked codes matched the dense grid in all 102,912 checks. Trial resampling retains paired probes within trials. These intervals describe repeated executions on one platform, not independent robots or sites.]

The near contrast was −0.01854 reads per probe \[−0.02309, −0.01423\]; the independent contrast was +0.00082 \[−0.00105, +0.00245\]. The second estimate is compatible with either direction. The near difference comprised −126 on 1,117 clear probes, −35 on 1,694 observed stops and +2 on 5,765 footprints with holes. The advantage again came mainly from clear queries. The short-range alternative selected after UR10e needed 703 near and 370 independent reads. At a 2% offset floor `zeros` still saved 89 reads over `point10`, unlike UR10e. The short-range control and offset sweep were fixed before this second test was scored, after the initial analysis lock.

== Sensor scores do not establish early warning
Sixty test trials have anomaly intervals and seven are successful controls. Only one has an explicit unintended environment collision label, together with robot disturbance. Drops, occlusions and disturbed books are different events. The full-trial force AUROC was 0.407 \[0.193, 0.626\] and torque 0.448, versus 0.637 for length and 0.450 for force over the first 30 steps. CRIA and HSR thus do not support a portable rule that large jumps indicate failure. Their tasks and labels differ.

The largest fraction of zero-status flips between consecutive depth frames at eight-pixel spacing gave 0.671 \[0.493, 0.833\]. Averaging within-test force and visual ranks gave 0.523 \[0.339, 0.715\]. This fusion uses the entire cohort and is retrospective. No threshold was chosen on test. Intervals use the same stratified bootstrap as Table 7; seven controls severely limit precision. Neither anomaly intervals nor wrench peaks provide an independently timed contact reference.

*Split audit.* The first reproduction failed a uniqueness check. Training trial 041 and test trial 103 share all 589 frames. Hashes of the depth, RGB, rendered-body, pose, wrench and annotation files agree. We retained the locked test above. Excluding 103 leaves 60 anomalies and six controls. Near reads were 665 versus 824 and independent reads 344 versus 337, preserving both differences. Force, visual and re-ranked fusion AUROCs became 0.461, 0.675 and 0.561. A fitted model should keep this pair in one split.
#pagebreak()
= Which comparisons are identifiable?
For a fixed recorded depth grid, all code paths can be evaluated on exactly the same input. Their cost difference is observed in the replay. A choice of *how to acquire* the grid changes what is observed, when it is observed and possibly what the robot does next. Encoded bytes are not measured joules.

== An observational equivalence argument
Let $H$ be the pre-action history, $A$ a sensing and control decision, and $Y$ binary task success. Suppose a target policy chooses an unlogged action on a set of histories of positive probability. Construct two mechanisms that agree on the distribution of all recorded histories, actions and outcomes. On just the unsupported pairs, set the potential success of that action to zero in one mechanism and one in the other. Every recorded statistic remains identical. The target values differ by the target probability mass on those pairs for a single decision with fixed history distribution.

For illustration, the empirical reference in the 96 UR10e records is 26/96 under the strict definition. If an alternative acquisition and control regime is wholly unsupported, its average binary success on those same requests is bounded only by zero and one. Its difference from the reference can range from −26/96 to +70/96. These are logical bounds, not a confidence interval or a claim that either extreme is plausible. The argument does not require a robot to test archive retrieval.

To evaluate a new policy from logged actions instead, one would need a consistent intervention definition, outcome ascertainment, conditional exchangeability, overlap at the relevant histories, and known or defensibly estimable action probabilities for weighting \[15\]. For a sequential policy these conditions must hold along its induced histories. A simulator can impose missing response laws; replay cannot verify them. A camera reporting full images cannot establish the latency or noise of instrument-level regional readout by software cropping.

== Evidence needed to revise this conclusion
The archive search covered named benchmarks and a bounded screen of public catalogues. The repository records queries and access limitations. We found no matched regional and full-frame interventions with calibrated sensor cost, independent contact traces and final task outcomes in the inspected releases. This is a statement about those records. A source with randomized acquisition, or sufficiently supported logged decisions with validated measurement and assignment models, could change it. A physical sensor bench alone could resolve the cost question. It would not by itself establish a change in contact risk.
#pagebreak()
= Interpretation and prior work
Hierarchical visibility tests \[1\], depth compression \[2\] and masked occlusion culling \[11\] already exploit the spatial structure of depth. Range-extremum encodings \[12\] address the position of an extremum in arbitrary rectangles without consulting the array. Our narrower question permits archive fallback and asks for one threshold decision on a footprint. The position prefix is evidence for rejection, not a depth approximation for rendering. We make no general lower-bound or algorithmic priority claim.

RAPPIDS \[3\] uses depth measurements for trajectory-dependent free-space tests. FOUND-IT \[8\] adjusts scene-graph granularity to the task. VA-TAMP \[9\] interleaves sensing and planning using persistent object memory. StageCraft \[10\] explicitly combines task-relevant reconstruction, simulation rehearsal, execution feedback and asset reuse. Integration alone is not an open priority claim. Our fixed-candidate task does not compare robot success with any of those systems. No JPEG-like compression ratio or learned latent world model is evaluated.

The results narrow the design question. A location can certify a stop without a read, but the near advantage over ten-bit depths came mainly from clear probes. Such an index does not explain how to acquire missing geometry. Under a fixed sample cap, the same summary can help when goals recur, yet leave too little budget for distant goals. Storing full patches reduced repeat observations slightly in the clustered experiment. Choosing a policy requires valuing abstentions and contacts separately. The present data do not identify a universal optimum.

== Limits and decisive next experiment
The controller uses hand-specified rules and a fitted threshold. It neither reconstructs hidden articulated geometry nor predicts contact forces. The measured archives lack paired acquisition policies with independent contact outcomes, and the simulated camera assumes independent access to arbitrarily located patches at fixed pitch. Neither test establishes deployment latency. Forget, summary, full cache and the local window share the fine pitch. The uniform grid changes pitch and margin. A denser mask, tuned quantizers or a more capable selector could change the ranking. Static fixtures limit extrapolation.

An external test should pair synchronized, calibrated coarse and local measurements with independently recorded clearance and contact outcomes. Randomize the policy within layout blocks. Include thin, specular and moved objects, a registered-memory baseline, and a trained active-sensing policy. Charge acquisition, repositioning and computation. Freeze evaluation scenes and costs before access. Panel review and a power calculation using physical pilot variance should precede confirmatory testing. This draft cannot substitute for those measurements.

== Transparency
The protocol is a local plan and not a public preregistration. Code, deterministic seeds, per-query outcomes, scene hashes and analysis scripts accompany the draft. Third-party frames are obtained from the providers. The work used AI-generated code, text and automated critique. No human peer review, signing author, institutional endorsement or submission is represented.
#pagebreak()
= References and replication notes
#let doi(s) = link("https://doi.org/"+s)[#text(fill:sea)[#s]]
#let arx(s) = link("https://arxiv.org/abs/"+s)[#text(fill:sea)[arXiv:#s]]
#set enum(numbering:"[1]",spacing:.65em)
+ Greene, N., Kass, M. & Miller, G. Hierarchical Z-buffer visibility. SIGGRAPH (1993). #doi("10.1145/166117.166147")
+ Hasselgren, J. & Akenine-Möller, T. Efficient depth buffer compression. Graphics Hardware (2006). #doi("10.1145/1283900.1283917")
+ Bucki, N. & Mueller, M. W. Rectangular Pyramid Partitioning Using Integrated Depth Sensors (RAPPIDS): A Fast Planner for Multicopter Navigation. IEEE Robotics and Automation Letters (2020). #doi("10.1109/LRA.2020.3003277")
+ Scharstein, D. et al. High-Resolution Stereo Datasets with Subpixel-Accurate Ground Truth. GCPR (2014). #doi("10.1007/978-3-319-11752-2_3")
+ Schöps, T. et al. A Multi-view Stereo Benchmark with High-Resolution Images and Multi-camera Videos. CVPR (2017). #doi("10.1109/CVPR.2017.272")
+ Sturm, J. et al. A benchmark for the evaluation of RGB-D SLAM systems. IROS (2012). #doi("10.1109/IROS.2012.6385773")
+ Todorov, E., Erez, T. & Tassa, Y. MuJoCo: A physics engine for model-based control. IROS (2012). #doi("10.1109/IROS.2012.6386109")
+ Maggio, D. et al. FOUND-IT: Foundation-model-first Task-driven 3D Scene Graphs with Granularity on Demand. Preprint (2026). #arx("2605.25371")
+ Chintalapudi, S. et al. Visibility-Aware Task and Motion Planning with Task-Centric Perception. Preprint (2026). #arx("2611.16213")
+ Yi, Y. et al. Rehearse Before You Act: Closed-Loop Scene Reconstruction for Robotic Manipulation. Preprint (2026). #arx("2612.04330")
+ Hasselgren, J., Andersson, M. & Akenine-Möller, T. Masked Software Occlusion Culling. High-Performance Graphics (2016). #doi("10.2312/hpg.20161189")
+ Golin, M. et al. Encoding 2-D Range Maximum Queries. Preprint (2011). #arx("1109.2885")

+ Consoli, L., Ferrari, A. & Carricato, M. From Registration to Manipulation: Evaluating Point Cloud Registration Methods for Robotic Pick-and-Place. Zenodo (2026). #doi("10.5281/zenodo.22874375")
+ Qiao, Y. et al. MAIA: Anticipating Interaction Anomalies in Contact-Rich Manipulation via Multimodal World Models. Preprint (2026). #arx("2610.21686"). CRIA, revision `af288f2`.
+ Swaminathan, A. & Joachims, T. Counterfactual Risk Minimization: Learning from Logged Bandit Feedback. ICML (2015). #link("https://proceedings.mlr.press/v37/swaminathan15.html")[PMLR 37].
+ Thoduka, S., Gall, J. & Plöger, P. G. A robot dataset of successful and failed placement executions. Zenodo (2021). #doi("10.5281/zenodo.4578539")
+ Back, S. et al. GraspClutter6D: A Large-scale Real-world Dataset for Robust Perception and Grasping in Cluttered Scenes. #arx("2504.06866"). Related benchmark in \[13\]; no offline trials used.

== Reading the results
`expanded/raw` contains one compressed table per view. The column `min` is the hidden dense reference and is never a traversal input. `roi` counts touched tiles. `global` is the entire image size in tiles, a bookkeeping reference rather than a competing strategy. `summary.csv` and `contrasts.csv` use family weighting; `strata.csv` weights individual queries. `temporal.csv`, `contact.csv` and `board.csv` contain the stress tests. A negative pick denotes abstention. The retained payload in `board.csv` counts values only.
