#set document(title: "Which observations should train a depth sampler?", keywords: ("selective feedback", "sampling", "depth reconstruction"))
#let ink = rgb("18384a")
#let teal = rgb("12665e")
#let sans = "Libertinus Serif"
#set page(paper: "a4", margin: (x: 24mm, top: 23mm, bottom: 24mm),
  header: [#set text(font: sans, size: 9pt, fill: teal)
  SELECTIVE FEEDBACK #h(1fr) Depth reconstruction #h(8pt) / #h(8pt) 24 reads per frame
  #v(-4pt)#line(length: 100%, stroke: .5pt + teal)],
  footer: context [#set text(font: sans, size: 9pt, fill: ink)
  Which observations should train a depth sampler? #h(1fr) #counter(page).display("1 / 1", both: true)])
#set text(font: "Libertinus Serif", size: 11.5pt, lang: "en", fill: rgb("18222b"))
#set par(leading: .70em, justify: true)
#show heading: set text(font: sans, fill: ink)
#show heading.where(level: 1): set text(size: 19pt)
#show heading.where(level: 2): set text(size: 13pt, fill: teal)
#let tab(cols, ..cells) = {
  set text(font: sans, size: 10pt)
  table(columns: cols, stroke: none, inset: (x: 5pt, y: 4.3pt),
    fill: (x, y) => if y == 0 { rgb("dcece9") } else if calc.odd(y) {rgb("f3f6f7")},
    align: (x,y) => if x == 0 {left} else {right},
    ..cells.pos())
}
#let cap(body) = block(above: 5pt, below: 10pt, text(font: sans, size: 9.5pt, fill: ink, body))
#let cite(n) = super(str(n))
#block[#set par(justify: false)
#text(font: sans, weight: "bold", size: 26pt, fill: ink)[Which observations should train\ a depth sampler?]]
#v(4pt)
#text(size: 14pt, fill: teal)[A paired intervention on selective feedback at fixed sensing cost]
#v(5pt)
#block(inset: (left: 12pt, right: 9pt, y: 6pt), stroke: (left: 2pt + teal))[
*Abstract.* A depth sampler can use a measurement twice. It replaces a stale tile and supplies a training label. We separate these uses by drawing 12 random tiles and choosing 12 by score. Two regressions learn from opposite halves of the same observations. On six previously studied camera recordings, training on random labels reduced one-step reconstruction loss on each recording averaged over shared histories, by .00676 on average. When each learner controlled its own cache, mean loss instead rose by .00147. In a new simulation with persistent changes, the autonomous gain was .00909, but the matched gain did not clear a prespecified uncertainty threshold. We show how the paid random sample identifies an expected one-step comparison even when the proposed replacements depend on that sample. The comparison does not establish the value of handing the learner control.
]
== One read has two consequences

Suppose the sampler repeatedly revisits a doorway because the last view changed. The next measurement tells it whether the doorway changed again. It cannot tell the sampler what happened elsewhere. A random visit to a wall supplies a different label, but it also replaces a stored image of the wall. If reconstruction improves, which change helped?

This is a selective labels problem#cite(1) with a changing target. A label is the discrepancy between a current tile and its cached version. Reading the tile sets that discrepancy to zero and alters the next label. In contrast to optimizing information age alone,#cite(2) we care about the error of the entire reconstructed frame. A static surface can be old and accurate. A recent tile can already be wrong.

== Two observations that motivated the intervention

The earlier V43 experiment fitted a second regression to 24 uniform labels while retaining the greedy sampler's cache. One-step loss fell on four camera prefixes, most sharply on sitting xyz, where greedy never revisited 123 tiles. Uniform labels cost about 21 extra reads per training step. A second experiment, V52, put exploration inside the budget. Its primary policy reserved eight slots for random reads and trained on all observations. It lost on average to both greedy selection and cycling.

These results answer different questions. V43 spent extra reads on a proposal that never controlled its state. V52 changed both the fit and the images available next time. We compare fits at equal label count on exactly the same observations, then let each fit determine its own subsequent observations.

#pagebreak()
= Two interventions on the same 24 reads

A frame has $N=192$ equal tiles on a 12 by 16 grid. We pay for a full reference frame once. At decision $t$ the policy knows only past reads and its randomization. Let $y_i$ denote the error of cached tile $i$ just before refresh, averaged over its pixels. For two valid depths in millimetres, the pixel loss is $min(1, abs(d-d') / 500)$. One missing depth costs one, two cost zero. The post-write loss for set $B$ is
$ L(B) = 1/N sum_(i in.not B) y_i. $
Each policy reads exactly 24 distinct tiles. We use complete frames only to score reconstructions after the policies have committed. The scene evolves independently of all actions.

== A common score and three sources of training data

For each tile compute the row $x_i=(1,a_i/8,r_i,n_i,m_i,a_i r_i)$ from age in frames, last observed pre-write error per elapsed frame, mean of that rate over existing horizontal and vertical neighbours, and cached missing fraction, respectively. Initial rates are zero. With training rows $X$ and labels $y$, update $G arrow.l 0.95 G+X^top X$ and $h arrow.l 0.95 h+X^top y$ from zero. Rank by decreasing $x_i (G+I)^(-1) h$, then older age, then smaller row-major index. Features and labels refer to the state before writing. All 24 observed tiles update their rate, timestamp and cached depth, irrespective of which rows enter the regression.

Draw a simple random sample $U$ of 12 without replacement. Fill $D$ with the best 12 remaining tiles. Drawing $U$ first leaves every tile eligible to supply a random label. It also makes $D$ depend on the draw. Both halves come from one paid batch.

#tab((1fr, auto, auto, auto), [Fit], [Training rows], [Cache writes], [Physical reads],
  [A · all observations], [U and D (24)], [24], [24],
  [R · random labels], [U (12)], [24], [24],
  [S · selected labels], [D (12)], [24], [24])
#cap[*Table 1.* R and S differ in the rows used to fit the score. A supplies the shared history. Its larger training set also changes the effective strength of the ridge penalty.]

*Matched state.* A chooses the actual reads. Two auxiliary fits learn from its U and D respectively. Each proposes the same U plus its own best 12 outside U. Score both on A's pre-write cache. Neither proposal changes A's future. The difference tests the training rule conditional on this history, including the effect of all earlier fitting decisions.

*Own feedback.* Start R and S afresh and give them the same sequence of random draws. Each chooses its remaining reads, writes its own cache, and updates its own fit. Now even the error observed on a common random tile can differ. We also run A, greedy top 24 trained on all reads, and a cyclic scan that visits every tile once in eight decisions. Each arm has its own budget. The two auxiliary fits require no additional reads.

#pagebreak()
= What the paid labels identify

Fix a decision, its logged history and the current potential errors $y_i$. Assume these errors do not depend on the current draw or proposal, writes are exact, and both complete rankings are determined before drawing $U$. Assume $U$ is conditionally uniform without replacement. No independence between tiles or across time is required. We first consider arbitrary fixed sets of 24 tiles, $B_R$ and $B_S$.

*Fixed proposals.* Put $z_i=y_i (bold(1)_(i in B_S)-bold(1)_(i in B_R))$. Then $L(B_R)-L(B_S)=sum_i z_i/N$. Its estimate $sum_(i in U) z_i/12$ is unbiased because each tile enters U with probability $12/N$. This is the equal-probability Horvitz and Thompson argument.#cite(3) It applies to each fit's pure top 24. It fails if we substitute the realized mixed proposals. On U both proposals always agree, so the substituted estimate is identically zero.

== Integrate over the draw before estimating the gap

*Proposition.* Let $m=12$ and $r_K (i)$ be the one-based rank under fit $K$. The probability of entering the ranked half at rank $r$ is
$ q(r) = 1/binom(N,m) sum_(h=max(0,r-m))^m binom(r-1,h) binom(N-r,m-h), $
with infeasible terms zero. Write $w_i=q(r_S (i))-q(r_R (i))$. For mixed proposals $B_K (U)$ the following estimate uses only paid random labels:
$ hat(Delta) = 1/m sum_(i in U) y_i w_i, quad EE[hat(Delta)] = EE[L(B_R (U))-L(B_S (U))]. $

*Proof.* To reach the ranked half, tile $i$ must escape U. Of its $r-1$ predecessors, at least $r-m$ must be drawn into U. Choosing $h$ such predecessors and $m-h$ successors counts exactly the admissible draws in the expression for $q$. Total inclusion probability is $m/N+q(r)$ since the two ways to enter are disjoint. Subtraction cancels the uniform term. By linearity of expectation the desired gap is $sum_i y_i w_i/N$. These weights are fixed before the draw. Applying the fixed sample-mean argument to $y_i w_i$ proves the claim. #h(1fr) $square$

The conditional variance is $(1-m/N) S^2/m$, where $S^2$ is the finite population variance of $y_i w_i$ with denominator $N-1$. This follows by expanding the second moment with joint inclusion probability $m(m-1)/(N(N-1))$ for distinct tiles. The estimator targets a draw average, not the difference for a particular realized pair.

*Where identification stops.* With deterministic greedy logging a tile outside the chosen set can have error zero or one without changing the log at this step. Two proposals differing on that tile then have gaps differing by $1/N$ with all other errors fixed. Uniform sampling removes this support problem for the conditional mean. It does not reconstruct the future cache either proposal would have produced. For that comparison we replay both policies on complete exogenous worlds.

#pagebreak()
= The sign reverses on recorded camera paths

The TUM RGB-D benchmark#cite(4) supplies complete depth frames. The historical V43 probe scored decisions 2 through 159 on four prefixes, with the greedy cache fixed. Across 16 random streams per movie, random labels reduced one-step loss every time. Mean differences were −.00050 for walking static, −.00278 for walking xyz, −.00168 for sitting static and −.05262 for sitting xyz. The last movie accounts for most of the apparent advantage.

V52 used six different Freiburg 1 recordings. Choosing 16 tiles by score and eight at random from the remainder reduced the share aged at least 32 frames from 6.88% to 2.39% against greedy. Mean loss nevertheless rose from .19936 to .20308, against .20002 for cycling. Only floor beat both baselines. The test required all six. Reserving 12 slots for the oldest tiles yielded .19351 descriptively but lost to greedy on rpy and 360. That exploratory result did not motivate a confirmatory claim here.

== Retrospective paired replay

We reuse all six V52 recordings. For each, take the first 401 depth frames in timestamp order, floor-divide the stored values by five to obtain millimetres and split each 640 by 480 image into 40 by 40 pixel tiles. After initialization score all 400 decisions. Pair policies by movie and PCG64 permutation seed 6310 through 6313. Average the four streams within movie, then weight movies equally. Neither frames nor streams count as independent movies.

#tab((1fr,auto,auto,auto,auto,auto,auto), [Recording], [Matched R], [Matched S], [R − S], [Own R], [Own S], [R − S],
  [xyz],[.17093],[.18073],[−.009800],[.17127],[.17130],[−.000035],
  [rpy],[.26459],[.26643],[−.001836],[.26785],[.26327],[+.004578],
  [360],[.27878],[.29281],[−.014028],[.28055],[.27753],[+.003020],
  [desk2],[.25488],[.25784],[−.002955],[.25656],[.25488],[+.001677],
  [floor],[.06075],[.06668],[−.005931],[.05842],[.06208],[−.003660],
  [room],[.23191],[.23792],[−.006018],[.23379],[.23057],[+.003218],
  [*Mean*],[.21031],[.21707],[*−.006761*],[.21140],[.20994],[*+.001466*])
#cap[*Table 2.* Mean normalized pixel loss. Negative differences favor R. Differences use unrounded values. Matched proposals share A's state. Own policies share draws but can disagree on past reads.]

On 360, changing only the fit saved .01403 on the shared cache. Giving each fit control cost R .00302 against S. Three other recordings also switched sign. Removing any one movie kept the matched mean between −.00775 and −.00531 and the autonomous mean between +.00084 and +.00249. These ranges measure sensitivity to the six movies, not population uncertainty.

R won all 24 matched movie-stream comparisons. Its own-feedback advantage on xyz was only .000035 and appeared in two of four streams. Only floor favored R under its own feedback in all four. A used all available labels and averaged .20770, lower than either restricted fit but above both greedy and cycling.

#pagebreak()
= A fresh test with known change probabilities

We fixed the generator, replay code and decision rule in a local commit before scoring. Each episode contains an initial frame and 240 decisions. Every tile has constant depth, initially 1000 or 1750 mm with equal probability. Independent flips between these values incur unit error against the previous value. In the persistent regime the leftmost four columns flip with probability .32 per frame and all other columns with .008. In the moving regime the hot band advances four columns every 30 decisions and wraps around. In the null regime each tile flips with probability .5.

The chance of an error after $a$ frames at a fixed flip rate $p$ is $(1-(1-2p)^a)/2$, since an odd flip count changes the depth. This saturates near one half for hot tiles. Hence even a correct estimate of average error per elapsed frame need not extrapolate linearly. The moving regime also breaks the link between historical and current rates.

== A conjunctive test of practical improvement

Each regime uses 40 paired episodes. For regime index $j=0,1,2$ in the order above and replicate $k=0,...,39$, PCG64 seeds are $73000+100j+k$ for depths and $83000+100j+k$ for draws. We form approximate 95% Student intervals using the standard deviation of episode differences divided by $sqrt(40)$ and multiplier 2.022691. The primary claim required both persistent upper endpoints below −.001. That margin corresponds to about one fully erroneous tile every five frames. It is a design choice, not a measured application tolerance.

#tab((1fr,auto,auto,auto,auto), [Regime], [History], [R − S], [95% interval], [R wins],
 [Persistent],[Matched],[−.001340],[−.001842 to −.000837],[35/40],
 [Persistent],[Own],[−.009089],[−.010264 to −.007914],[40/40],
 [Moving],[Matched],[+.000022],[−.000432 to +.000476],[21/40],
 [Moving],[Own],[−.006542],[−.008096 to −.004988],[39/40],
 [Null],[Matched],[−.000068],[−.000296 to +.000160],[21/40],
 [Null],[Own],[−.000054],[−.000900 to +.000791],[21/40])
#cap[*Table 3.* One observation is an entire episode. Moving and null intervals are descriptive. The intervals describe variation under the generator and policy lottery, not uncertainty about camera deployments.]

*The primary test failed.* The persistent matched endpoint of −.000837 permits gains smaller than the margin, even though both intervals exclude zero. Moving yielded a nearly zero matched contrast and a sizable autonomous gain. This is the opposite caution to the recordings. A small matched contrast can coexist with a large difference between the histories the policies produce.

In the null, every unread tile disagrees with its stored value with probability one half, conditional on any past and any causal choice. Every policy writing 24 tiles therefore has expected loss $168/(2 times 192)=.4375$. Both contrast intervals include zero. Differences in age alone cannot yield predictable gains in this regime.

#pagebreak()
= What the random reads buy

#tab((1fr,auto,auto,auto,auto,auto,auto,auto), [Source],[R],[S],[A],[Greedy],[Cycle],[Write],[Displace],
 [Recordings],[.21140],[.20994],[.20770],[.19936],[.20002],[−.08076],[+.01044],
 [Persistent],[.13158],[.14067],[.13771],[.20993],[.12046],[−.09250],[+.00752],
 [Moving],[.13676],[.14330],[.13885],[.14234],[.12698],[−.05124],[+.00599],
 [Null],[.43667],[.43672],[.43680],[.43706],[.43764],[−.03189],[+.00012])
#cap[*Table 4.* First five columns give autonomous losses. Write and Displace are paired loss differences on A's trajectory, defined below. They use different reference caches and cannot be added.]

*Write.* A second output cache accepts only D writes throughout the trajectory. All 24 reads still update A, which determines every subsequent action. On recordings, retaining U in the output lowered loss by .08076 compared with discarding those pixels. Even in the null we expect a gain of $12/(2 times 192)=.03125$ from writing 12 more tiles. This control measures the cumulative value of those writes under a fixed read stream. It does not compare against another allocation of 24 writes.

*Displace.* On the same A pre-write cache, compare the mixed action to A's unrestricted top 24. The random allocation cost .01044 immediately on recordings and .00752 in persistent. This control holds prior learning fixed and spends all 24 slots either way. It excludes any future learning benefit. Cycling beat both restricted learners in the two structured simulations, despite R's advantage over S. In persistent, 34.61% of greedy tile decisions ended at age 32 or more, compared with .93% for R, 3.97% for S and zero for cycling.

== Which targets do the labels represent?

On the camera paths, the mean selected label exceeded the full pre-write mean by .19565. The random excess was .00008. Equivalently the ranked half overrepresents high errors, as one hopes a ranker will. A biased estimate of the population mean need not make a bad ranking. The matched proposals differed on 9.59 of 12 discretionary slots on average. In the null they differed on 9.83 despite little loss difference.

#tab((1fr,auto,auto,auto,auto), [Source],[Pure full],[Pure paid],[Mixed full],[Mixed paid],
 [Recordings],[−.014106],[−.014309],[−.006761],[−.006914],
 [Persistent],[−.003663],[−.003220],[−.001340],[−.000809],
 [Moving],[−.000659],[−.001476],[+.000022],[−.000233],
 [Null],[−.000063],[+.000425],[−.000068],[+.000587])
#cap[*Table 5.* Matched R minus S. Full uses withheld evaluator pixels. Paid uses U only. The pure comparison was prespecified. The mixed estimator and its empirical check were added after scoring.]

The paid estimates can miss even the sign of a small realized contrast. The proof concerns expectation over the current draw. It offers no guarantee that the realized sample will resolve a practical margin or that the same proposal wins after repeated writes.

#pagebreak()
= Interpreting a change of sign

A shared cache turns regression training into a controlled comparison. With both fits evaluated on A's state, neither can benefit from making a large error disappear on the preceding frame. The selected half is defined by A's preferences. Its labels describe the places A already pays to see. The random half represents the whole current error field in expectation. On the six recordings, fitting to that half improved A-state proposals even without V43's additional observations.

Once the fits act, three things change together. The cached reference changes, the estimated innovation rates change, and S trains on its own preferred tiles instead of A's. Even R can observe a different response to an identical random query. Subtracting the matched contrast from the autonomous contrast would mix all three changes. We cannot attribute that difference to an isolated feedback coefficient. A logger trained on another distribution could also reverse the matched ranking.

== Scope and limitations

The intervention identifies which observations enter the regression, not whether the policy can learn anything from its other reads. All reads still inform the features through the cached image and innovation rates. Removing that information would define a different policy. Equal training counts control the number of rows but do not equalize their information content, correlations or effective regularization. The six-feature ridge model need not capture nonlinear change probabilities. Neither the discount nor the split was optimized here.

The camera paths are retrospective and few. Frame order substitutes for elapsed physical time. The simulation provides independent realizations under known parameters, with no spatially correlated motion, invalid regions or changing viewpoints. Its independent tiles do not represent a new set of camera recordings. The common null expectation checks accounting but cannot rule out every implementation error. A sensor whose motion changes with the reconstruction would violate the exogenous replay assumption. The budget counts tiles, not power, latency or actuator travel.

== Reproducibility

The local protocol and runner were committed as #raw("eb75198") before the new scores. The accompanying archive gives every run's seed pair, mean losses, age statistics, controls and decision digest. An independent program regenerated the 144 runs, looked up each cached tile by its last read time and checked every digest and numeric field. The archival V43 and V52 summaries are historical comparisons and do not enter the new test.

== References
#set text(size: 9.6pt)
#set par(leading: .45em, hanging-indent: 12pt, justify: false)
1. H. Lakkaraju, J. Kleinberg, J. Leskovec, J. Ludwig and S. Mullainathan. The Selective Labels Problem: Evaluating Algorithmic Predictions in the Presence of Unobservables. KDD, 2017.
2. R. D. Yates, Y. Sun, D. R. Brown III, S. K. Kaul, E. Modiano and S. Ulukus. Age of Information: An Introduction and Survey. IEEE Journal on Selected Areas in Communications 39, 1183–1210, 2021. doi:10.1109/JSAC.2021.3065072.
3. D. G. Horvitz and D. J. Thompson. A Generalization of Sampling Without Replacement from a Finite Universe. Journal of the American Statistical Association 47, 663–685, 1952. doi:10.1080/01621459.1952.10483446.
4. J. Sturm, N. Engelhard, F. Endres, W. Burgard and D. Cremers. A Benchmark for the Evaluation of RGB-D SLAM Systems. IROS, 573–580, 2012. doi:10.1109/IROS.2012.6385773.
