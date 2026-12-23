#set document(title: "What a depth index must remember", author: "Research draft")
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
#text(25pt,fill:navy,weight:"bold")[What a depth index must remember]
#v(1.5mm)
#text(15pt,fill:sea)[Query distributions, exact certificates and the limits of adaptation]
#v(4mm)

*Abstract.* When can a small geometric index preserve the decisions of a much larger one? We study exact threshold queries on a recorded depth raster. For a fixed traversal, every potential tile read is controlled by an interval of depth cuts. These intervals are nested within each query. The same partitioning algorithm can therefore optimize average reads, a hard budget exceedance rate or a weighted combination. If the possible thresholds are known, a direct code reproduces all local clearance and obstruction certificates. With eight thresholds and 64 possible witness pixels, the local interface has exactly 513 distinguishable states.

Two prospective experiments on Bonn RGB-D sequences failed to reach a specified 10% reduction. Fitting depth cuts saved 4.44% over cell quantiles. Allocating bits between depth and position saved 4.20% over a stronger baseline. Even selecting among the eight realized layouts after viewing each test batch could save only 5.71% on the second experiment. Forecast mismatch reversed the gains. On six further Washington sequences, the finite-support code matched the full-precision reference on all 49,152 plane queries. But for 456 queries derived from object boxes, a new index would scan over eleven times as many samples as direct evaluation. The useful distinction is between preserving a known query interface and estimating an uncertain workload. Neither logical savings nor exact digital answers establish faster sensing or safe robot actions.

= The decision before a question arrives
A depth image may be available when an archive is built but costly to access later. A caller asks whether every recorded sample under a footprint exceeds a threshold. In one application the thresholds may be a short list of operating planes. In another they depend on a previous frame. A generic compressor can assign the same precision to both workloads. We ask when that choice wastes information and whether a forecast justifies its cost.

Hierarchical depth rejection and masked occlusion culling already use geometric summaries to avoid work \[1,2\]. Bitmap indexing optimizes binning to reduce candidate checks \[3\]; Proteus designs range filters against sample queries \[4\]. Maximizing the number of intervals hit by a limited number of points is also established \[5\]. Our question is narrower. When do global early termination and a local depth bound permit an exact reduction to that problem? What breaks it? We test the reduction with real depth images \[6,7\] and constructed requests. We do not learn a 3D scene generator.
#pagebreak()
= When a cut saves a read
A query has a digital disc $D$ and integer threshold $t$ from 1 through 32,766. Every raster value is in $[0,32767]$. Zero represents missing data and blocks clearance. Each 16 by 16 tile has four 8 by 8 cells. In each cell we store a bin for the minimum and a region containing its first minimizing pixel in row order. The same integer cuts $E$ delimit half-open bins across the image. The two outside edges are 0 and 32,768. A cell can rule out a blocker if its lower edge exceeds $t$. A witness region entirely inside $D$ proves obstruction if its upper edge is at most $t+1$.

Check all witnesses first. Otherwise visit intersecting tiles by squared minimum pixel distance to the disc centre, then row and column. Skip a tile if all overlapping cells rule out a blocker. A fine read examines its actual in-disc samples and stops on a blocker. The archive remains available; a read is a logical request for one 512-byte tile. The original image, its transmission and the index are separate costs.

== Theorem 1. A nested interval for each eligible tile
For analysis only, truncate the unpruned order immediately after the first tile containing a true blocker, or retain all tiles if none blocks. Let $a_i$ be the least true minimum of any cell overlapping $D$ in retained tile $i$. Let $c$ be the least true cell minimum with a contained witness anywhere in the query, or infinity if none. Set
$ l = min(c,t), quad r_i = max(a_i,t + bold(1)_(c <= t)). $
The count $R$ equals the number of retained intervals $(l,r_i]$ that contain no cut. Empty intervals always contribute a read.

*Proof.* A pruned tile cannot contain a blocker. Thus if no witness ends the query, the first true blocker is still reached, and subsequent tiles are irrelevant. An obstruction certificate exists precisely when $c <= t$ and a cut falls in $(c,t+1]$. A tile is pruned precisely when a cut falls in $(t,a_i]$, interpreted as empty for $a_i <= t$. For $c <= t$ these intervals join without a gap. Otherwise only the second matters. Their union is $(l,r_i]$. Any cut in it eliminates that read. All left endpoints coincide, so sorting right endpoints sorts intervals by inclusion. #h(1fr) $square$

*Example.* Take $t=10$, $c=9$ and eligible cell minima 15, 12 and 9. The three intervals end at 15, 12 and 11. A cut at 13 eliminates one read; a cut at 11 eliminates all three. If $c>10$ and a minimum is 9 outside the disc, its tile may require a read at every precision. Local ambiguity remains after quantization vanishes.
#pagebreak()
= Optimizing a workload
Sort the right endpoints within each query as $r_1 <= dots <= r_m$. More than $b$ reads occur exactly when $m>b$ and the interval ending at $r_(b+1)$ is unhit. For any nondecreasing loss $f$ of read count, give interval $j$ the weight $f(j)-f(j-1)$. Unhit intervals form a prefix, so their weight sums to $f(R)-f(0)$. Unit weights minimize mean reads. Weight one only at $b+1$ minimizes the chance of leaving a query undecided under a budget of $b$. This is an identity for individual queries, including ties.

== From traces to a table
Let $g_0 < dots < g_m$ include both outside edges. Define $C(i,j)$ as the total weight of intervals with $g_i <= l <= r < g_j$. An interval remains unhit exactly when both endpoints fall in the same bin. For $k$ bins the empirical optimum on the grid follows the recurrence
$ F(1,j)=C(0,j), quad F(k,j)=min_(k-1 <= i < j) (F(k-1,i)+C(i,j)). $
The last bin partitions the unhit intervals into two disjoint sets, proving the recurrence by induction. Backtracking gives one optimum. After ranking $N$ endpoints, a two-dimensional cumulative sum and the direct recurrence take $O(N+k m^2)$ time and $O(m^2+k m)$ space. The implementation uses integer counts for the two losses tested. It resolves equal minima in favour of the first predecessor.

An unrestricted empirical solution needs only the distinct right endpoints. Move each useful cut right to the smallest endpoint of any interval it hits. All previously hit intervals still contain it. Coincident cuts can merge; arbitrary unused positions can pad the table. This is an in-sample bound. We use a smaller, image-dependent grid when fitting to independent design samples. No unobserved audit outcomes enter a deployed table.

== Why traversal order matters
Refinement cannot increase reads under Theorem 1. It can double them if tiles are re-ranked by lower depth. Put a disc of radius 5 at pixel (15,15) of a 32 by 32 raster, set the centre to 5, (8,8) to 4 and (8,23) to 1, and all other samples to 100. Let $t=6$. The two low witnesses lie outside the disc. With one bin the centre tile comes first and stops. Adding a cut at 3 makes the nonblocking tile containing 1 outrank it. The count rises from one to two. `workload_checks.py` executes this construction. Our optimizer makes no claim for a re-ranked traversal.
#pagebreak()
= The cost of an exact local interface
Suppose the caller can request only $s$ distinct thresholds $t_1 < dots < t_s$. One cell contains $p$ possible minimizing pixels. For each threshold and footprint, the interface must say whether the minimum is above threshold, and if not, whether its designated pixel is contained. These are local certificates; the second answer need not reveal all obstructing pixels.

== Theorem 2. Exactly $1+s p$ states suffice and are necessary
Assume the footprint family can separate any two pixels in this cell, and the minimum can realize every rank. A single state encodes all minima above the last threshold. Otherwise store the index of the first threshold at least as large as the minimum and the designated pixel. This is sufficient for both questions. Distinct ranks produce different first answers at some threshold. For any common active rank, take a threshold that activates it and a footprint separating the two pixels. The second answers differ. Thus all states are distinguishable. Independent cells realize every tuple of these states, requiring at least $ceil(n log_2 (1+s p))$ bits for $n$ cells in a fixed-length message reproducing these local responses. #h(1fr) $square$

The lower bound is for an interface with separating footprints, for example singletons. Restricted discs near image borders need not separate all pixels. The upper bound does not need that assumption. It applies to every tested disc. The lower bound is not for all algorithms answering final decisions with access to a backing store. Such algorithms may store nothing and read everything. It also does not hold for arbitrary changes of traversal requiring the relative order of within-bin depths.

*Eight planes.* With $s=8$ and $p=64$, store rank times 64 plus position, or 512 for the inactive state. Seven base-513 digits fit in a 64-bit word. The 4,800 cells of a 640 by 480 raster occupy 686 words or 5,488 bytes including padding. A general separating local interface needs at least 5,402 whole bytes. A straightforward full minimum and location uses 21 bits per cell, or 12,600 bytes. All comparisons assume fixed known planes; a variable sorted list must also be transmitted. The prototype expands the packed words to a temporary 6,000-byte array for batched queries. Persistent size is not peak memory.

A simpler construction puts a cut at each $t_j+1$ and keeps exact positions. Every bin then gives the correct threshold predicate. The two encodings preserve the same fixed-order read sequence. This eliminates fitting when the support is known. It says nothing about how often real applications have such support.
#pagebreak()
= Experiment 1. Forecasting a threshold law
We sampled 16 disjoint adjacent depth pairs at evenly spaced starts in each of 12 Bonn sequences and two Washington sequences. The first four pairs calibrate historical alternatives. Each of the remaining 12 targets receives 512 new questions per law. Radii 5, 11, 23 and 47 occur equally often. Centres are uniform conditional on fitting. Track thresholds use the previous pixel, replacing zero by 2,000, plus an integer uniform on −48 to 48 and clipping to the legal range. Uniform thresholds range from 400 to 6,000. The eight planes are 600 to 2,700 in steps of 300. Laws share centres but design and audit use different random streams.

For each dense target, we generate 2,048 pilot queries from a known law. These are synthetic design samples on the actual image, an advantage over historical forecasting. The optimizer sees the target at construction, never the audit requests. The grid combines fixed candidates and image quantiles. A table with 16 bins and exact locations occupies 6,034 bytes, including 34 bytes for edges. The benchmark tests fresh draws conditional on each pair, not transfer of a trained model to new environments.

#align(center)[#tab(columns:(auto,auto,auto,auto),align:(left,right,right,right),
[Method],[Track reads],[Over one],[Table + raster],
[Historical fit],[37,735],[5,950],[6,034 B],
[Pilot reach quantiles],[26,358],[4,605],[6,034 B],
[Current cell quantiles],[25,781],[4,083],[6,034 B],
[Greedy coverage],[24,766],[4,056],[6,034 B],
[Mean fit],[24,636],[4,009],[6,034 B],
[Exceedance fit],[26,012],[3,843],[6,034 B],
[64 bins, 2 by 2 location],[15,842],[2,093],[6,130 B])]
#caption[*Table 1.* Bonn, 73,728 track queries. Counts above one read describe abstentions if only one read were allowed. The last row changes location precision and consumes 96 additional bytes.]

*W1 failed.* The ratio of paired sample means gives a 4.44% reduction, below the 10% criterion. The difference was −0.01553 reads per query (paired sequence bootstrap 95% interval −0.02097 to −0.00986; 11 of 12 improved, two-sided sign test $p=0.00635$). In Washington, reads fell from 6,441 to 5,840. The two sequences support a direction only. *W2* reduced exceedances by 166 versus the mean fit (−0.00225 per query, −0.00313 to −0.00138) while raising total reads by 5.59%. Washington changed from 1,099 to 1,086 exceedances; its interval includes zero.
#pagebreak()
= How much can better fitting recover?
In Bonn, 8,358 of the 25,781 baseline reads were inevitable for this fixed order and exact witness location even with unquantized depths. Fitting removed 1,145 of the 17,423 remaining reads (6.57%). After seeing the audit draws the best 16-bin grid solution needed 18,530 reads. Expanding to all relevant interval endpoints reduced this to 17,723. Neither retrospective table was available when the queries arrived. The unrestricted solution recovers a further 807 reads over the grid oracle, smaller than the 6,106 gap between the pilot fit and that oracle.

#image("workload_results/workloads.svg",width:100%)
#caption[*Figure 1.* A, Bonn first experiment. Each fitted table uses a separate assumed law. B, second experiment. The solid point uses only validation draws. The open point allows a different arm per pair after inspecting the audit draws. Lines denote the remaining potential gain, not confidence intervals.]

== Distribution shifts reverse the decision
Applying the track fit to uniform queries cost 14,023 reads versus 8,805 for cell quantiles. On planes the same comparison was 25,908 versus 14,309. The track fit lost in every Bonn sequence under both shifts. Fitting to the corresponding laws instead gave 7,147 and 9,662 reads. Greedy coverage was close to dynamic programming for matched track (130 extra reads); the optimization guarantee alone offers little evidence for paying the construction cost.

There is a useful distributional bound for fixed tables. Give each query the difference $d$ between the two read counts. The change in this contrast between two laws is bounded by the range of $d$ times their total variation distance: subtract the minimum, normalize to the unit interval and integrate its level sets. More concretely, mixing a share $p$ of uniform questions into the empirical track workload changes the fitted-minus-cell total to $-1145(1-p)+5218p$. The switch occurs at 18.0%. With planes it occurs at 9.0%. These are interpolations of aggregate contrasts on equal-sized batches, not independently observed shift events.
#pagebreak()
= Experiment 2. Choosing what to store
We locked a second test on 12 numbered Bonn runs after observing Table 1. We sampled 16 pairs each, disjoint in raster content from the first experiment, and weighted the ten activity families equally. For the change task, choose a centre with previous depth $d>=2$ and ask whether any current sample under the disc is at most $d-1$. Missing current values also block. This measures a raster inequality without camera registration. It does not identify motion or physical contact.

Each cell receives ten bits. Alternatives allocate 4, 6, 8 or 10 bits to depth and the rest to position. A common allocation includes 6,000 bytes of cells, a one-byte tag and a 514-byte table slot. Formula-based codes regenerate their edges. Only the chosen payload persists. We fit two tables on 1,024 draws and choose the lowest read count among eight candidates on another 1,024. Each task has a separate 512-query audit per target. Ties follow insertion order. The selector evaluates simulated alternatives at build time, not eight simultaneous indexes during service.

#align(center)[#tab(columns:(auto,auto,auto),align:(left,right,right),[Method],[Change],[Planes],
[Cell quantiles 4/6],[0.37540],[0.19841],
[Cell quantiles 6/4],[0.21733],[0.16777],
[Cell quantiles 8/2],[0.21915],[0.20934],
[Fitted 6/4],[0.22737],[0.16140],
[Fixed plane support],[0.52790],[0.13698],
[Validation selection],[0.20822],[0.13698],
[Full precision reference],[0.14313],[0.13698])]
#caption[*Table 2.* Reads per query, equal activity weights. The omitted candidates are fitted 4/6 and two 10/0 formulas. The reference uses a full minimum and its exact position; it is outside the budget.]

*W3 failed.* Selection beat the strongest single arm on the change task in nine of ten families (−0.00912, paired interval −0.01478 to −0.00428), but the reduction was 4.20%. It chose quantile 6/4 on 106 targets, quantile 8/2 on 63 and fitted 6/4 on 23. Even taking the minimum realized cost among all eight payloads separately for every audit batch gives 0.20492, a 5.71% ceiling on this sample. It cannot bound a new representation.

*W4 held.* All 192 plane selections chose the support code. Across 98,304 plane questions it matched every reference count, totalling 13,587. Reusing the change choice took 18,241 reads. The 35.63% penalty uses family means, not the ratio of those raw totals.
#pagebreak()
= External checks and a counterexample to amortization
The other six Washington archives initially timed out. We recovered all six after the first two experiments and evaluated them separately. The track fit needed 19,910 reads against 22,613 for cell quantiles. On change questions selection used 11,067 reads against 15,010 for 6/4 but 11,395 for 8/2. Relative to the stronger alternative the saving is 2.88%. In the plane task the packed 5,488-byte code and full-reference counts agreed on all 49,152 queries, totalling 3,642 reads. These six sequences are a replication within the Washington collection, not six independent sites.

== How often would these questions be asked?
As a post hoc check, we used all eight Washington sequences. For each previous-frame box in the same 16 pairs per sequence we inscribed a digital disc at its floored midpoint. We set the threshold to the previous centre depth minus one. The location, size and depth therefore come from recorded data, but the request rule is ours. Of 483 annotations, 27 lacked usable centre depth. Of 456 questions, 439 blocked. At most 11 distinct thresholds were needed per image. A table built for each known batch required eight fine reads versus 26 for 6/4 and 13 for 8/2. It also inspected 17,349 index entries.

Direct evaluation of every in-disc pixel would inspect 3,181,176 samples before accounting for overlap or early exit. Building one index on each of the 121 nonempty targets touches at least 37,171,200 samples. Thus even a perfect index cannot repay a dedicated initial scan for this one pass in a sample-count model. If requests are fully known at construction, computing and caching the answers is itself a stronger alternative. The finite-support theorem matters when future footprints are unknown.

== Measured cost of building and serving
Seven interleaved runs after warmup, one target per protocol on an Intel Core i9-14900HX, measured Python and NumPy in memory. For the first track target the median total for 512 queries was 272.90 ms (169.43–328.32) for fitting and 6.62 ms (4.83–8.24) for cell quantiles. Serving alone took 6.21 versus 4.97 ms with overlapping ranges. The corresponding change totals on the first numbered balloon pair were 716.00 versus 5.19 ms. For planes the direct support code took 8.35 ms (4.72–11.23), overlapping 6/4 at 9.55 ms (4.65–13.80). Separate profiling attributed 0.173 of 0.199 seconds in track fitting to trace extraction. The implementation does not demonstrate a speedup. No timing includes loading images from disk or generating audit requests.
#pagebreak()
= Scope, reproducibility and prior work
The geometry determines which intervals exist. The query law determines their weights. The strongest evidence is for the distinction between exact support and a forecast. Knowing eight thresholds can eliminate quantization loss; estimating a broader law can increase cost after modest shifts. A more precise depth representation can even hurt when traversal order changes. None of these statements estimates a robot's response to an unexecuted action.

*Study design.* The local records `2c92e34`, `c760b5c` and `789fdc0` precede the respective workload, precision and replication analyses. They are not public preregistrations. We used earlier TUM data during development. For Bonn we divide unsigned depth by five with integer flooring. For Washington we retain stored values. We do not infer equal physical thresholds across devices. Across 32 sequences the 1,024 sampled rasters have distinct decoded hashes. Nearby frames, repeated tasks and shared laboratories remain dependent. Intervals are descriptive paired percentile intervals from 10,000 sequence or family resamples (seed 4578539), without a multiple-testing adjustment. No query-level independence is assumed for inference.

*Verification.* The three stages performed 9,928,704 method-by-query checks against direct raster answers with no discrepancies. Many checks reuse the same questions. The count excludes the annotation analysis and 64,512 separate small-domain checks. We enumerated every subset of seven interior cuts on three test rasters, four location precisions and 42 questions, comparing direct traversal, interval counts, budget exceedances and optimal tables. The reproduction command regenerates the deterministic tables and figure. Machine timing is separate. Raw images and annotations remain with their providers.

*Limitations.* Existing work already optimizes query boundaries and partial interval coverage. Our proposed contribution is the reduction for geometric certificates with early stopping and the resulting loss transformation. A complete priority claim would require broader comparison. No measurements establish frequent reuse of a static raster, naturally occurring query streams, energy savings, latency on a storage device or closed-loop performance. An appropriate next test needs recorded request traces, acquisition and rebuild times, cache behaviour and a strong direct-scan comparator on the same system.

== References
#set text(size:9pt)
#let doi(s) = link("https://doi.org/"+s)[#text(fill:sea)[#s]]
#set enum(numbering:"[1]",spacing:.48em)
+ Greene, N., Kass, M. & Miller, G. Hierarchical Z-buffer visibility. SIGGRAPH (1993). #doi("10.1145/166117.166147")
+ Hasselgren, J., Andersson, M. & Akenine-Möller, T. Masked Software Occlusion Culling. HPG (2016). #doi("10.2312/hpg.20161189")
+ Rotem, D., Stockinger, K. & Wu, K. Optimizing candidate check costs for bitmap indices. CIKM (2005). #doi("10.1145/1099554.1099718")
+ Knorr, E. R. et al. Proteus: A Self-Designing Range Filter. SIGMOD (2022). #doi("10.1145/3514221.3526167")
+ Damaschke, P. Refined algorithms for hitting many intervals. Information Processing Letters 118, 117–122 (2017). #doi("10.1016/j.ipl.2016.11.001")
+ Palazzolo, E. et al. ReFusion: 3D Reconstruction in Dynamic Environments for RGB-D Cameras Exploiting Residuals. IROS (2019). #link("https://www.ipb.uni-bonn.de/data/rgbd-dynamic-dataset/")[Bonn RGB-D Dynamic Dataset].
+ Lai, K., Bo, L., Ren, X. & Fox, D. A Large-Scale Hierarchical Multi-View RGB-D Object Dataset. ICRA (2011). #link("https://rgbd-dataset.cs.washington.edu/dataset/rgbd-scenes/")[RGB-D Scenes].
