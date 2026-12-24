#set document(title: "Reachability with retained repairs and bounded disturbance memory")
#set page(paper: "a4", margin: (x: 23mm, top: 23mm, bottom: 22mm), numbering: "1", header: context if counter(page).get().first() > 1 [#text(size: 8.5pt, fill: rgb("466170"))[RETAINED REPAIRS #h(1fr) FINITE REACHABILITY]])
#set text(font: "Libertinus Serif", size: 11pt, lang: "en")
#set par(justify: true, leading: 0.61em, spacing: 0.83em)
#set heading(numbering: "1.1")
#let ink = rgb("164d62")
#let rust = rgb("a24625")
#show heading: set text(fill: ink)
#show heading.where(level: 1): set text(size: 15pt)
#show heading.where(level: 2): set text(size: 12pt)
#show figure.caption: set text(size: 9.5pt)
#let tab(cols, head, ..body) = {
  set text(size: 9.5pt)
  table(columns: cols, inset: (x: 5pt, y: 3.2pt), align: (left,) + (right,) * (cols - 1), stroke: none,
    fill: (x, y) => if y == 0 { rgb("e0ecee") } else if calc.even(y) { rgb("f3f6f7") },
    table.hline(stroke: 0.8pt + ink), table.header(..head), ..body.pos(), table.hline(stroke: 0.6pt + ink))
}
#let note(body) = block(width: 100%, inset: (x: 11pt, y: 7pt), stroke: (left: 1.6pt + ink), fill: rgb("f1f6f7"), body)
#align(center)[#text(size: 21pt, weight: "bold", fill: ink)[Reachability with retained repairs and bounded disturbance memory]]
#v(3pt)
*Abstract.* When a command arrives only after a cache update completes, motion can change the next delivery decision. Replaying the delivery sequence of an undisturbed trajectory can then exclude reachable positions. We derive an outer approximation for a finite controller that repairs a prefix of mismatches and retains partial writes. It groups cache products by position, held command and the last $k$ disturbance choices. We prove nested containment, construct a general finite system separating each pair of adjacent depths and identify when the approximation is exact. Exhaustive propagation on eleven finite cases checks 136,596 reachable state occurrences. On two new grids, retaining two choices reduced excess position counts from 767 to 25 and from 1,070 to 52. Both refinements processed more records than exact propagation. One new ring had no position error to remove. The joint precision and record target held in only three of six primary cases. We trace a remaining false alarm to a repairable cache assembled from incompatible histories. The bounds concern discrete states under specified service rules.

= How can a map change a reachable set?

A controller repairs a local representation before it issues a command. If the update is incomplete, the plant repeats its previous command. Two histories can reach the same position holding the same command but carry different partial maps. One update may finish while the other stalls. Even a controller that computes identical geometric answers on identical inputs can therefore move differently after a disturbance.

Suppose a monitor asks whether the plant can occupy one specified cell at a future tick. A schedule computed on the nominal path is cheap to replay. It can also give a false exclusion. Allowing either command at every step avoids this error but can give many false alarms. Exact forward propagation resolves both questions by carrying each cache. Its state space grows exponentially with the number of slots.

We examine a finite alternative between these extremes. A product stores the possible tags in each slot separately. Instead of combining all histories at a given position and held command, we distinguish a bounded suffix of the disturbance word. A choice of zero at a disturbance opportunity counts. A deterministic tick does not evict information. This distinction matters when a short burst precedes a long interval without disturbances.

== Relation to earlier analyses

Stability analyses under bounds on consecutive misses or bursts ask what a specified family of loss words permits [1, 2]. Deadline-aware control also studies how to act on misses [3]. Here the objective is a finite set of positions, and the service rule generates loss words jointly with motion. A bound conditional on a supplied family of losses remains useful when that family covers the actual process.

#pagebreak()
Abstract interpretation has long represented possible cache contents [4]. Trace partitioning separates paths before a join loses information [5]. We use these established ideas. Our contribution is the conditional transfer for retained prefix repairs, the refinement and separation results for a disturbance clock, and an exact accounting of the error at three different projections. We do not propose a new general theory of trace partitioning.

= Finite service and motion

At the start of tick $t$ the state is $(x,h,c)$, a position, a held command and a vector of $W$ tags in $A = {0,1,bot}$. The empty tag $bot$ never matches a binary view. At a fixed $(t,x,h)$ the view $v$, a permutation of all slots, a fresh command $p$ and a nonnegative integer budget $b$ are deterministic. Positions and commands range over finite sets. The initial state is known. Each tick has a known nonempty disturbance alphabet $E_t$. All words in the Cartesian product of these alphabets are allowed.

In permutation order list all mismatches between $c$ and $v$. Repair the first $b$ of them, or all if fewer, by overwriting with the matching tag. Retain the resulting $c'$ even on a miss. With $m$ mismatches, set
$ d = bold(1)[m <= b], quad u = cases(p & "if" d = 1, h & "otherwise"), quad s' = (F_t(x,u,e),u,c'), quad e in E_t. $
The held command records the applied action, even if the disturbance cancels its displacement. Exact propagation starts with the singleton and takes all such successors, merging identical triples at equal times. Induction on word length proves both inclusions between this recursion and reachable states. Time is implicit in every layer. We label post-action layers by the tick just executed, starting at zero.

#figure(grid(columns: (1fr, auto, 1fr, auto, 1fr), align: center+horizon, gutter: 5pt,
  note[Current position and held action #linebreak() $x,h$], [$arrow.r$],
  note[View and repairs #linebreak() $v,c mapsto d,c'$], [$arrow.r$],
  note[Apply $p$ or $h$ #linebreak() then disturb by $e$]),
  caption: [Two quantities return to the next tick. Motion determines the next view. Retained tags determine what that view costs to validate. The fresh plan depends on the current view, even under a forced delivery schedule.])

== Two comparators

The *nominal mask* records delivery bits on the zero-disturbance trajectory. Every branch of the replay still senses, repairs and plans locally but uses the recorded bit to select its action. A sufficient condition for equality with exact propagation is that every unforced bit at every reachable replay state agrees with that mask. Then each step has the same successors, by induction. A discrepancy need not change positions if both commands agree. Section 5 gives a case where they differ.

The *blind bound* retains only $(x,h)$ and permits either action at each step. It contains the exact pairs because it includes the actual action at every source. For full-state scoring we lift each blind pair by all $3^W$ possible caches. Its size reflects ignorance of tags even when some tags can never recur.

#pagebreak()
= A nested family of cache products

A box $B$ is the Cartesian product of nonempty slot sets $B_i subset.eq A$. Joining boxes takes coordinate unions. For each service bit, we need the smallest product containing all possible updated caches for that bit. An impossible branch is absent. This distinction prevents delivery from inheriting stale tags.

== Conditional repair transfer

A slot is forced dirty if it excludes $v_i$. It is possibly dirty if it admits any other tag. Over any interval of the scan the possible dirty counts are every integer between the two corresponding totals. Each optional mismatch can be chosen independently. Thus the delivery branch exists exactly when the minimum total is at most $b$ and has singleton output $v$. A miss exists exactly when the maximum exceeds $b$.

*Lemma 1.* For a slot $i$, let $[l,r]$ be the dirty count interval in the strict prefix and $s$ the maximum in the strict suffix. The following rules give the exact projection of the miss outputs onto slot $i$.

#figure(tab(2, ([Output at slot $i$], [Necessary and sufficient condition]),
 [An allowed wrong tag survives], [$r >= b$],
 [The allowed correct tag stays], [$r+s > b$],
 [A wrong tag becomes correct], [Wrong tag available, $l < b$, $min(r,b-1)+1+s > b$]),
 caption: [Union all applicable contributions. A correct output can arise either by matching initially or by spending a repair.])

*Proof.* A wrong tag survives if the prefix can spend the entire budget. That choice plus the current mismatch ensures a miss. A matching slot spends no work, so the two other regions must be able to exceed the budget together. For a repair at this slot, the prefix must spend less than $b$. Its largest feasible count below $b$ maximizes total work while leaving a repair. Choose that count and a maximal suffix. Independence makes the choices simultaneous. Conversely any actual miss supplies the required counts for the relevant row. This proves each projection, although different slots may have different witnesses. $square$

A first pass counts forced and possible mismatches. The next pass maintains the prefix and subtracts its maximum and the current possible mismatch from the total maximum to get $s$. Each branch therefore costs linear work in $W$ for this alphabet. The transfer is monotone under box inclusion: the concrete inputs for either bit can only grow, as can their images and coordinate projections.

== Retain choices only at opportunities

Call a tick with more than one possible disturbance an opportunity. Let $q_k$ be the last at most $k$ choices at opportunities in chronological order. Begin with an empty suffix. For each record $(x,h,q_k,B)$ compute the feasible service branches of Lemma 1. For each branch and each $e in E_t$, apply the corresponding action and form the next key $(F_t(x,u,e),u,q'_k)$. Append $e$ and truncate on opportunities. Otherwise copy the suffix. Join only at identical successor keys. The initial product is the exact cache. Depth zero is the earlier single product per pair, denoted V51 in the archive.

#pagebreak()
== Containment, exactness and limits

*Theorem 1.* Let $R$ be the exact triples at any layer, $D_k$ the union of products at depth $k$ after dropping suffixes, and $L$ the blind pairs lifted by all caches. Then
$ R subset.eq D_(k+1) subset.eq D_k subset.eq L. $
If $k$ covers all opportunities so far, $D_k = R$.

*Proof.* Carry the actual suffix of each history. Initially its cache lies in the corresponding singleton. If it lies in the source product, the true service branch exists, and Lemma 1 includes each updated tag. Applying the actual disturbance leads to the correct successor label. The join only enlarges the product. This proves the first inclusion for every history, including those that coincide as triples.

Truncating a longer suffix commutes with its update. Inductively each fine product lies in the product at its truncated key. Monotonicity preserves this relation for each service bit. Both updates use the same view, permutation, action and disturbance on that branch. Every fine contribution therefore lies in the corresponding coarse contribution. Coordinate union preserves inclusion. The blind update always permits that action. Finally, retaining every opportunity identifies the entire disturbance word since other ticks have only one choice. Determinism and the known start imply a unique trajectory per word. Singleton products stay singleton until a join, and identical full words cannot give different caches. $square$

*Proposition 2.* For each finite $k$ there is a two-slot system with a position in $D_k$ absent from $D_(k+1)$ after projection.

*Construction.* Start stopped. A first binary disturbance sets the position to its value. On the next tick, observe `01` or `10` according to that position, with budget two and a stop plan. This overwrites both tags. For $k >= 1$ that tick begins a sequence of $k$ further binary opportunities. Each sets position to the latest disturbance, independently of action. Between the initial overwrite and the end of these opportunities, use view `00` and budget zero. Every such update misses and preserves the cache. For $k=0$ reset the position deterministically on the overwrite tick.

Now ask for `00` with budget zero, planning motion to cell one on delivery and to cell zero under the held stop. At depth $k+1$ the first bit is still known. Both possible caches miss. At depth $k$ every fixed suffix occurs with either first bit at a common position and held command. Joining `01` and `10` admits `00`. A spurious delivery reaches one. This uses a general finite transition map, not the additive motion of the experiments. It proves that no fixed depth suffices uniformly. $square$

== Propagation cost

For $N$ positions, $H$ held commands and at most $E$ disturbance options per tick there are at most $N H E^k$ records per layer. With $P$ input records and $Q$ output records, direct suffix copying takes $O(P E (W+k))$ work and $O((P+Q)(W+k))$ space under expected constant-time dictionary access, apart from sensing and planning. Each record contributes at most two service branches. The suffix may distinguish paths already merged by exact propagation. Neither record count nor this bound implies a speed advantage.

#pagebreak()
= Finite experiments

The local lock (5649756) included the solver. Its text lost the superscript twos in both grid formulas. The corrected protocol follows the committed code. The four earlier cases were known at design time. We committed the new solver and English protocol locally at `5649756` before scoring. This was not an external preregistration. The primary cohort consists of three new conditions, each run cold and warm. A separate saturation control makes the nominal mask exact by design. We enumerate every allowed disturbance sequence through forward state merging. The cases share rules and layouts. They are fixed comparisons, not independent samples.

#figure(tab(7, ([Case], [Domain], [Slots], [$b$], [Ticks], [Opportunities], [Words]),
 [Rings 2, 3, 4], [17], [9], [2, 3, 4], [16], [every 4], [81 each],
 [Grid], [61 × 59], [49], [14], [28], [every 4], [78,125],
 [R], [23], [11], [3], [18], [every 2], [19,683],
 [B], [23], [11], [3], [18], [ticks 0 to 8], [19,683],
 [G], [31 × 29], [25], [8], [21], [every 3], [78,125],
 [S], [23], [11], [11], [18], [every 2], [19,683]),
 caption: [All periodic schedules start at zero. Each opportunity offers zero and every axial unit step. Ring and grid cases above R start cold. Lowercase c and w denote cold and warm starts for R, B and G. S starts warm.])

Begin at the origin stopped. Cold caches are empty. Warm caches hold the complete time-zero view before the first tick. Add the applied step and then the disturbance, wrapping coordinates. Choose the cardinal direction with the fewest marked offsets strictly ahead by dot product. Break ties east, south, west, north, with south increasing the second coordinate. Omit vertical steps on rings. The view covers consecutive centered offsets or a centered square. Scan by increasing row then column, reversing the entire order on odd observer coordinate sum plus tick, except on the old rings which always scan left to right.

The 17-ring marks 1, 4, 5, 9, 13 and $2t+3$. The 23-ring marks 0, 3, 6, 7, 12, 16, 18, 22 and $5t+2$. On the old grid mark each wrapped cell $(i,j)$ satisfying $mod(i^2+7i j+3j^2+17i+31j,37)<8$ and add $(2t+3,3t+1)$. On G use $mod(3i^2+5i j+2j^2+11i+7j,41)<13$ and add $(3t+7,5t+4)$. Moving marks also wrap. Overlapping marks count once.

== Outcomes and decision rule

At each post-action layer form sets of positions, pairs and triples. For each projection let $A$ be the approximation and $T$ the exact set. Count $|T without A|$ false exclusions and $|A without T|$ false alarms for singleton membership queries. Sum over layers, counting a cell once per tick, irrespective of how many paths reach it. These counts give neither probabilities nor trajectory incidences. Overlapping products at the same pair count only once. The solver uses signed inclusion and exclusion over intersections, whose sizes are products of coordinate cardinalities. This scoring step can take exponential work in the number of boxes at a pair.

For each primary case, require a positive depth-zero position excess and at least a 50% reduction at depth two. Separately require fewer total input records than exact. Each test must hold in every primary case to support a uniform claim. Count a stored triple, pair or labelled product as one record. We exclude scoring and nominal schedule generation. Report maximum output layer size separately.

#pagebreak()
= What the bounds exclude

Across 208 layers, every exact triple belonged to each outer bound. The audit checked membership under *every* reachable suffix and checked each fine product against its parent before projection. Position equality sometimes concealed substantial cache error.

#let data = csv("results/summary.csv", row-type: dictionary)
#let rows = data.filter(r => r.method == "exact")
#let get(c,m) = data.find(r => r.case == c and r.method == m)
#let num(s) = {
  if s.len() <= 3 { s } else { num(s.slice(0,-3)) + "," + s.slice(-3) }
}
#let col(r,m,k) = num(get(r.case,m).at(k))
#let methods = ("box","last1","last2")
#figure(tab(8, ([Case], [Exact], [Mask lost], [Mask extra], [Blind], [$k=0$], [$k=1$], [$k=2$]),
  ..rows.map(r => (r.case, num(r.positions), col(r,"forced","missing_pos"), col(r,"forced","extra_pos"),
    col(r,"blind","extra_pos"), ..methods.map(m => col(r,m,"extra_pos")))).flatten()),
  caption: [Distinct positions summed over ticks. Exact gives the reachable total. The last four columns count only false alarms. No outer method excluded a reachable position.])

*The mask can fail even with a warm start.* In Rw choose west at opportunities 0, 2 and 4. Post-action positions through tick 5 are 0, 1, 1, 2, 2, 1. At tick 5 the actual update completes and the plan turns west. The nominal mask withholds the command. Across all possible disturbances its replay reaches only cells 3 through 9 then. Thus a query about cell 1 would receive a false exclusion. In S the budget always covers all slots, so this mechanism disappears and replay agrees on every triple.

*The precision target did not hold uniformly.* Five primary cases passed, including Bc where the entire improvement was one position at one tick. Rc had no excess at depth zero. Reporting a percentage for Rc would obscure that equality. Starting warm changed the depth-zero excess on the periodic ring from zero to 32. It also changed the exact dynamics, so this contrast does not isolate a property of the approximation alone.

#figure(tab(6, ([Case], [Exact triples], [Extra at 0], [Extra at 1], [Extra at 2], [Extra pairs at 2]),
  ..rows.filter(r => r.case.len() <= 2).map(r => (r.case,num(r.triples),
   ..methods.map(m => col(r,m,"extra_triple")),col(r,"last2","extra_pair"))).flatten()),
  caption: [Correlation loss after projecting away suffixes. Each extra triple is an impossible combination of position, held action and tags. In S, a complete rewrite erases prior cache differences before a decision can depend on them.])

In Rc, 23,172 impossible triples remained at depth two even though position sets were exact. On the old grid the single product added 53,081,310,935,418,918 triples to 37,623 reachable ones. Two choices reduced the excess to 38,956. A narrow projection cannot certify the internal state.

#pagebreak()
== The cost of distinguishing histories

#figure(tab(7, ([Case], [Exact], [$k=0$], [$k=1$], [$k=2$], [Peak exact], [Peak at 2]),
 ..rows.map(r => (r.case,num(r.sources),..methods.map(m => col(r,m,"sources")),num(r.peak),col(r,"last2","peak"))).flatten()),
 caption: [Source records summed over updates, then peak output records. Suffixes can keep identical exact states in separate records. The two measures have different orderings on G.])

Depth two used fewer sources than exact on all four new rings but on neither new grid. Only Rw, Bc and Bw met both targets. On Gc and Gw the depth-two peak was below the exact peak, yet the cumulative count was higher. On S the two methods represented the same triples, but two-choice propagation visited 805 records versus 300. Distinguishing histories past the point when they matter carries a cost.

#let bars(c) = {
  let ms = ("box", "last1", "last2", "exact")
  let labels = ([$k=0$],[$k=1$],[$k=2$],[Exact])
  grid(columns:(34pt, 112pt, 35pt, 112pt, 40pt), gutter: 5pt, align: (left,left,right,left,right),
    [*#c*], [False alarms], [], [Source records], [],
    ..ms.enumerate().map(((i,m)) => {
      let a = get(c,m)
      (labels.at(i), align(left+horizon,rect(fill: rust,width: int(a.extra_pos)/1100 * 110pt, height: 6pt)),
       num(a.extra_pos),align(left+horizon,rect(fill: ink,width: int(a.sources)/46000 * 110pt,height: 6pt)),num(a.sources))
    }).flatten())
}
#figure({set text(size:9pt); bars("Gc"); v(8pt); bars("Gw")},
  caption: [Grid tradeoff on common linear scales within each column. The one-choice method used fewer sources than exact in both cases. Its extra positions show the price paid for that saving.])

== Tracing the residual false alarm

In Bw disturbances stop after tick 8. At tick 13 a single spurious position survives refinement. Consider the source at cell 0 holding west, with suffix zero then east. Its depth-two product allows either binary tag in the first six slots and fixes the last five to `01001`. The view is `10011100100` in spatial order. Choosing the first six tags to match it leaves just three mismatches. The product therefore admits delivery and an eastward move to cell 1.

Across *all* exact suffixes at that pair there are just two caches. They need five and seven repairs. Neither permits delivery with budget three. Exact motion from every source misses cell 1 at that tick, even though all 23 cells were possible one tick earlier. The false alarm is a concrete decision error caused by an admitted combination of tags. Correcting only the final projection would leave its cause intact.

#pagebreak()
= Falsification and independent reconstruction

The audit uses complex coordinates and packed integers. It scans each product with a dynamic program indexed by dirty count capped at $b+1$. For each possible current tag it adds the matching or mismatching transition and unions output prefixes at equal counts. Those prefixes have identical remaining repair capacity and service status for any common continuation. This yields the conditional projections without relying on the inequalities of Lemma 1. A separate traversal counts a product union by disjoint first-tag values and recurses on the compatible tails. No term can contribute twice for the same complete cache.

The audit rebuilds the full exact state set both with and without suffix labels and compares after projection. It reconstructs 1,248 layer records, including sorted state fingerprints, and all 101 first discrepancies in the evidence. All 304 legacy method layers agree with the archived V51 records. Deliberately replacing one field in each of three separate copies of the evidence caused the audit to reject each copy. This is independent code in the same project, not external replication.

Two post-lock tests probe the derivation separately from the primary experiment. First, direct enumeration of every nonempty ternary slot domain, binary view and budget zero through $W$ for widths one through four gave 203,672 input configurations. Each feasible branch and conditional hull matched the scan rule. Relabelling coordinates covers other fixed permutations. Second, enumeration of the separation construction at depths zero through eight produced the extra position at each tested depth and removed it at the next. These tests do not enlarge the primary cohort.

= What transfers to other workloads?

The following studies motivate the model and limit its interpretation. They use different update semantics. We report them separately because none tests the coverage theorem in a physical system.

== Scheduled perturbations change the amount of work

A simulated controller steered through moving gates using a local map. Six scheduled interventions were consecutive or spaced ten ticks apart in a 60-tick cycle. Direct withholding suppressed a command. A remote observation edit left the queried geometry unchanged but could invalidate a plane. With full validation the threshold was four plane builds. Over-budget proposals were withheld. Runs ended at contact, completion or a fixed horizon. All assigned layouts count, even when a run ended before a scheduled edit.

#figure(tab(6, ([Study and policy], [Layouts], [Misses C], [Misses S], [Contacts C], [Contacts S]),
 [V7 direct], [192], [1,123], [1,124], [33], [16],
 [V7 edit, commit], [192], [456], [2,173], [13], [31],
 [V11 edit, commit], [128], [293], [1,458], [7], [18],
 [V11 edit, rollback], [128], [2,016], [755], [95], [8]),
 caption: [C denotes clustered assignment and S spaced assignment. V11 uses new paired layouts. Commit keeps the entire late update. Rollback restores the previous map. Neither is the partial prefix rule.])

The contrasts estimate total effects of assigned schedules within each simulation policy. Realized losses, exposure before termination and later views can all change. The reversal under rollback does not identify a spacing effect at equal loss counts. Conditioning on observed misses would select states downstream of the intervention.

#pagebreak()
== Service after a warm start

The original laser replay (V42) uses 32 angular sectors, a rotating service budget of 6, 9, 7 and 10 repairs, and a steering query over the six central sectors. A cold start can conceal an important distinction. After the first successful update, four admissions cannot overwhelm a service budget of at least six. Every changed slot is repaired on the next call. The cache is then complete again, so induction rules out further losses. To expose a real difference between the write rules we intervene once on admission, keeping service fixed.

We return to the same 75 windows. We initialize the map and held direction from scan zero, without charging this setup. Each 16-scan window supplies 15 scored demands. Admit four consecutive sectors on each demand, reversing the sweep in odd windows. On tick 4, replace this admission by a single refresh of all 32 inputs. Then return to the original sweep without shifting its clock. The sham omits that refresh. Repair dirty slots in increasing order. Retain the work within budget or discard the entire failed attempt. Repeat the held direction whenever the full map is unavailable. All arms see the same recorded scans.

A return by delay $j$ is guaranteed under retention once $sum_(i=4)^(4+j) b_i >= 32+4j$. Each earlier miss spent its entire budget on distinct outstanding work or work dirtied again within the four admissions. Thus the deadline in repair units survives the warm start. It gives no such cumulative credit under rollback.

#figure(tab(6, ([Site], [Pairs], [Misses R / D], [Loss R / D], [Better], [Worse]),
 [fr079], [236], [979 / 2,832], [24,306 / 26,088], [107], [61],
 [Intel], [44], [183 / 528], [5,608 / 5,732], [20], [16],
 [MIT], [20], [82 / 240], [1,708 / 1,636], [6], [10]),
 caption: [R retains partial repairs. D discards them. Loss sums deficits in clear prefix in 5 cm bins over all demands. Better and worse count paired schedules by loss under R. The other pairs tie. Each window has four service rotations.])

All sham replies arrived. In the burst conditions every retention run returned within five ticks, below the worst sufficient bound of seven. No rollback run returned during the 12 remaining demands including the burst. This last observation is censored. It says nothing about recovery beyond the window.

Only the written rule for this secondary replay was committed before scoring (9cd19fb). The executable followed the results. The rule required fewer misses and strictly lower aggregate geometric loss at every site. It failed on MIT. There retention cost 72 more bins over 300 demands, or 1.2 cm per demand. The largest increase on a single schedule was 70 bins at Intel. With only five MIT windows, this is a counterexample to the stated criterion, not an estimate of a site effect. Rebuilding just the six queried profiles always fits and attains zero loss by construction. That narrower output cannot answer other map queries. The injected burst is a controlled stress, not a measured arrival rate or a hardware overrun.

#pagebreak()
== A first delivery does not imply a fresh decision

The original scan replay (V42) starts with 32 cold sector profiles. At width four, after the initial observation at most four sectors receive new observations per tick. Each miss commits repairs up to that tick's budget. For a rotation of the repeating budgets $(6,9,7,10)$, a sufficient first delivery index is the earliest $j$ such that
$ sum_(i=0)^j b_i >= 32 + 4 j. $
If every update through $j$ missed, each would have used its whole budget, yet at most the right side could have become dirty. A strict positive residual would be impossible. The four rotations give 7, 6, 7 and 6. This is a cold-start bound for width four under this admission and commit rule.

The four phases of each of 75 fixed scan windows gave 300 schedules. Every schedule delivered by tick 7. Among 4,800 demands there were 1,545 misses, all before first delivery. Thus these data do not test recovery from later interruptions. Among 3,255 deliveries, 1,985 directions differed from the fresh choice. Of these, 420 tied and 1,565 lost clear distance on a six-direction measure capped at three metres. This is a geometric comparison at the recorded pose. A changed physical trajectory would require observations the recording cannot supply.

== Low reuse and no rollback on the measured host

In V53, five layouts, two passes, three radii and four methods each contributed 80 requests per trial. Excluding the initial build of 16 tiles in each of ten trials per radius, the full commit method rebuilt 11,882 of 12,640 tiles at *each* radius. Only 758 tile opportunities per radius avoided rebuilding. No request among 9,600 missed the 20 ms cutoff and no rollback occurred. This low-reuse workload cannot show what retention would do under actual rollback or establish a deadline guarantee.

= Scope and conclusion

A disjoint outer set rules out a specified discrete position at that tick. An intersection calls for a witness. The two-choice method reduced false alarms on both new grids, yet exact propagation used fewer source records there. The strict hierarchy explains why another fixed depth cannot guarantee precision on arbitrary finite systems. A useful next test is whether a query can direct refinement only to the histories that contributed to an ambiguous cell.

The proof depends on retained prefix writes, a fully specified start, exogenous disturbance opportunities and a deterministic view, plan, order and budget given the key and time. Queues, preemption, correlated disturbance constraints and hidden policy state require a larger state or a separately justified bound. No count here establishes runtime, continuous path clearance or physical safety.

#heading(numbering: none)[References]
#set text(size: 9pt)
#set par(spacing: 0.5em)
\[1\] M. Maggio, A. Hamann, E. Mayer-John and D. Ziegenbein. Control-System Stability Under Consecutive Deadline Misses Constraints. _ECRTS_, 2020. doi:10.4230/LIPIcs.ECRTS.2020.21.

\[2\] N. Vreman, A. Cervin and M. Maggio. Stability and Performance Analysis of Control Systems Subject to Bursts of Deadline Misses. _ECRTS_, 2021. doi:10.4230/LIPIcs.ECRTS.2021.15.

\[3\] P. Pazzaglia, C. Mandrioli, M. Maggio and A. Cervin. DMAC: Deadline-Miss-Aware Control. _ECRTS_, 2019. doi:10.4230/LIPIcs.ECRTS.2019.1.

\[4\] C. Ferdinand, F. Martin, R. Wilhelm and M. Alt. Cache behavior prediction by abstract interpretation. _Science of Computer Programming_ 35, 163–189, 1999. doi:10.1016/S0167-6423(99)00010-6.

\[5\] X. Rival and L. Mauborgne. The trace partitioning abstract domain. _ACM Transactions on Programming Languages and Systems_ 29(5), article 26, 2007. doi:10.1145/1275497.1275501.
