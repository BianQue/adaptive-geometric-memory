#let title = "When similar inputs carry obsolete labels"
#set document(title: title, description: "Paired experiments on online model updates in pursuit and hover")
#let ink = rgb("#152d40")
#let teal = rgb("#006b69")
#let rust = rgb("#9d3925")
#let muted = rgb("#42596a")
#let rule = rgb("#b6c8cf")
#let sans = "Arial"
#set page(paper: "a4", margin: (x: 23mm, top: 22mm, bottom: 22mm),
  header: context [#set text(font: sans, size: 9pt, fill: muted)
    Online model adaptation #h(1fr) Retrieval under abrupt changes #v(-3pt)
    #line(length: 100%, stroke: .55pt + rule)],
  footer: context [#set text(font: sans, size: 9pt, fill: muted)
    Closed-loop inference #h(1fr) #counter(page).display("1")])
#set text(font: "Libertinus Serif", size: 11.5pt, fill: ink, lang: "en")
#set par(justify: true, leading: .66em, spacing: .82em)
#set heading(numbering: "1.1")
#show heading: set text(font: sans, fill: teal)
#show heading.where(level: 1): set text(size: 16pt)
#show heading.where(level: 2): set text(size: 12pt, fill: ink)
#show heading.where(level: 1): set block(above: 1.1em, below: .7em)
#show heading.where(level: 2): set block(above: .9em, below: .55em)
#let caption(body) = block(width: 100%, above: 6pt, below: 10pt)[
  #set par(justify: false, leading: .48em)
  #text(font: sans, size: 9.5pt, fill: muted, body)]
#let tab(cols, ..cells) = block(width: 100%, above: 8pt, below: 2pt)[
  #set text(size: 10pt, font: sans)
  #set par(justify: false)
  #table(columns: cols, align: (x,y) => if x == 0 {left} else {right},
    stroke: (x,y) => (bottom: .45pt + rule), fill: (x,y) => if y == 0 {rgb("#e7f0f1")},
    inset: (x: 5pt, y: 4pt), ..cells)]
#let prior = csv("../../../study/volume_results/v50/tests.csv", row-type: dictionary)
#let hover = csv("results/tests.csv", row-type: dictionary)
#let panel(data, heading, keys, labels, low, high, ticks) = layout(size => {
  let w = size.width - 70pt
  let x(s) = 55pt + w * ((s - low) / (high - low))
  set text(font: sans, size: 9pt)
  block(width: 100%, height: 119pt)[
    #place(top + left, text(size: 10pt, weight: "bold", heading))
    #for v in ticks {
      place(top + left, dx: x(v), dy: 17pt, line(angle: 90deg, length: 82pt,
          stroke: if v == 0 {.9pt + muted} else {.45pt + rule}))
      place(top + left, dx: x(v)-14pt, dy: 103pt, box(width: 28pt, align(center, str(v))))
    }
    #for (i,key) in keys.enumerate() {
      let row = data.find(r => r.contrast == key)
      let y = 27pt + 20pt*i
      let hue = if calc.rem(i, 2) == 0 {teal} else {rust}
      let lo = x(float(row.lo))
      let hi = x(float(row.hi))
      place(top + left, dy: y - 4pt, labels.at(i))
      place(top + left, dx: lo, dy: y, line(length: hi - lo, stroke: 1.6pt + hue))
      for t in (lo,hi) {
        place(top + left, dx: t, dy: y - 3pt, line(angle: 90deg, length: 6pt, stroke: .8pt + hue))
      }
      place(top + left, dx: x(float(row.mean)) - 2.3pt, dy: y - 2.3pt, circle(radius: 2.3pt, fill: hue))
    }
  ]
})
#text(font: sans, size: 23pt, weight: "bold", title)
#v(2pt)
#text(font: sans, size: 14pt, fill: teal)[A paired test of online updates in pursuit and hover]
#v(8pt)
*Abstract.* A controller can benefit from updating its model and still choose the wrong observation for each update. We test whether an abrupt change reduces the value of retrieving the nearest historical input relative to using the latest available label. Earlier pursuit experiments found this decline under two large changes in target motion but inconsistent evidence at smaller changes. We test transfer in a vertical hover simulation where each thrust command shapes future training data. Across 24 independent fits with 32 paired trials each, the nearest rule lost a further 187.46 and 108.23 mm against the latest rule after downward and upward changes in efficiency. Both declines exceeded their half-dose counterparts in every block. Yet retrieval beat freezing by 236.34 and 114.45 mm. Correcting obsolete labels with privileged information removed most of the deficit. Retrieval already lost under unchanged dynamics, so the results establish a widening gap, not a reversal. The evidence concerns scheduled steps in two simulators.

= Which observation should guide the next update?

At hover, the same vertical velocity can occur before and after a motor loses thrust. A past command at that velocity is an excellent input match. Its measured response can be a poor guide to the next command. Acting on that response also changes which velocities the controller will encounter. This feedback makes the value of memory a question about trajectories, even when the update uses just one example.

#grid(columns: (1fr,1fr), gutter: 14pt,
  panel(prior, [A   Pursuit · change in gain (mm)], ("D_half_slow","D_slow","D_half_fast","D_fast"),
    ([Slow ½],[Slow full],[Fast ½],[Fast full]), -5, 2, (-5,-4,-3,-2,-1,0,1,2)),
  panel(hover, [B   Hover · change in gain (mm)], ("D_down15","D_down30","D_up15","D_up30"),
    ([Down ½],[Down full],[Up ½],[Up full]), -200, 0, (-200,-150,-100,-50,0)))
#caption[*Figure 1. The size of the change matters differently across tasks.* Points show the change since sham in latest minus nearest loss. Left of zero means retrieval lost ground. Bars show pointwise 95% intervals for the mean across 20 pursuit or 24 hover blocks. Some intervals are narrower than a marker. The panels use different horizontal scales.]

We distinguish two predictions. The first is that retrieval loses ground at both large shifts. The second is that each full shift costs more than the corresponding half shift. The pursuit results motivate the first but provide mixed evidence for the second. Hover tests both predictions and allows a direct intervention on label content.

#pagebreak()
= What the paired intervention identifies

Let $N$, $L$ and $F$ denote losses for nearest retrieval, latest-label updates and frozen weights. Nearest retrieves the most similar input whose response has already been observed. Latest uses the most recently observed response. Each controller acts on its own observations after a shared prefix. For a fixed trial and shift $d$, define
$ G(d) = L(d) - N(d), quad B(d) = F(d) - N(d), quad D(d) = G(d) - G(0). $
Positive $G$ favors retrieval over another learner with the same number of updates. Positive $B$ favors it over stopping updates. Zero denotes the sham world. Subtracting its gain removes the difference already present under unchanged dynamics. The dose contrast $Q = D(d) - D(d/2)$ asks whether the full shift is worse for retrieval than the half shift in the same direction.

== A pathwise identity and its limits

*Proposition 1.* On any common loss scale, a decline in retrieval gain means that the gain from updating rather than freezing grew less for retrieval than for latest. It places no sign constraint on the gain from either updater over freezing.

*Proof.* Put $A(d) = F(d) - L(d)$. Then $G = B - A$, so
$ D(d) = (B(d) - B(0)) - (A(d) - A(0)). $
The frozen terms cancel before averaging. For any values of $G$ and $B$ choose $N$ sufficiently large and set $L = N + G$ and $F = N + B$. All three losses are nonnegative. Holding $G$ fixed thus permits either sign for $B$ or $A$. The identity survives paired averaging, but separate ratios with different denominators need not preserve the ranking. #h(1fr) $square$

The simulator supplies each potential trajectory by replaying the same exogenous draws. A frozen controller observes and replans. Its state need not equal the learner's state after branching. This design identifies total differences between specified policies within the simulator. It cannot separate a change in training information from a change in how much error a controller can remove. It does not require a parallel-trends assumption or identify effects in unobserved physical systems.

*Two ways to falsify a general claim.* If a large excursion takes the plant away from familiar states, the nearest input may be recent even in an unrestricted buffer. Retrieval need not lose ground. Conversely, a controller that repeatedly visits the same state may remain exposed to old labels. If the deficit persists when we correct the old responses, the shift in their values is insufficient to account for the observed loss.

== How this differs from prediction and replay benchmarks

Abuduweili and Liu [1] derive a prediction bound for slow variation and use memory to compensate for reliance on recent errors. The pursuit rule adapts their nearest-input selection to a different predictor and objective. A discontinuous step and cumulative control loss lie outside that comparison. In reinforcement learning, memory size can hurt performance [2], and replay capacity and updates per observation have distinct effects [3]. We hold the latter fixed and intervene on which mature example supplies a supervised gradient.

Test-time adaptation studies document dependence on model choice and shift type [4]. Fast motor adaptation can also operate through inferred state [5]. Freezing coefficients here disables one specific operation. It does not disable feedback or all forms of adaptation. We treat the fitted prior and its evaluation panel as one draw because trials that share a fitted model do not independently replicate its training.

#pagebreak()
= What the pursuit evidence already established

In the earlier pursuit experiments, a cart followed a one-dimensional target driven toward a new waypoint every 12 ticks. Target acceleration depended on position error and velocity with gains $(6,3)$, clipped at 6 m/s². After 64 ticks of 0.1 s the gains stayed fixed or moved to $(2,2)$ or $(18,5)$. Half shifts used the coefficient midpoints. The sensor added independent Gaussian noise of standard deviation 18 mm. The target stream was exogenous. The cart had bounded acceleration and actuator lag. The endpoint was mean absolute separation over the next 128 ticks.

== Retrieval can lose to latest while beating freezing

The nearest-label comparison (V50) used 20 fresh neural fits, each trained on 16 streams and evaluated on 64 new streams. A tanh network with eight hidden units mapped eight noisy positions to a position four ticks ahead. Before handover the cart tracked the current reading while the model learned by nearest retrieval. Afterward the cart followed forecasts. Both active rules took one squared-error gradient step at rate 0.001 per tick. Nearest selected by Euclidean distance to the current input among examples with observed endpoints. Latest used the endpoint that had just arrived.

#tab((1.25fr, .8fr, .8fr, .8fr, 1.4fr, 1fr),
  [Target], [$B$], [$G$], [$D$], [95% interval for $D$], [$D < 0$],
  [Sham],[−0.53],[0.93],[·],[·],[·],
  [Half slow],[−0.03],[1.79],[0.86],[0.10 to 1.62],[6/20],
  [Full slow],[2.01],[−1.86],[−2.79],[−3.43 to −2.16],[20/20],
  [Half fast],[−0.11],[−2.45],[−3.39],[−4.10 to −2.67],[20/20],
  [Full fast],[0.61],[−3.00],[−3.93],[−4.61 to −3.26],[20/20])
#caption[*Table 1. Pursuit gains in mm.* $B$ compares nearest with freezing and $G$ compares it with latest. The intervals describe block means. The last column counts blocks, not target streams.]

Thirteen Bonferroni-corrected one-sided sign tests required 17 of 20 blocks. Both full declines passed. The gain over freezing passed for slow (20/20) but not fast (15/20). Only 14 favored retrieval in sham. The full-minus-half contrast was −3.65 mm for slow (20 declines) and −0.55 for fast (15 declines). Limiting the search to 12 mature examples attenuated the full declines by 2.50 and 3.15 mm, positive in every block. This restriction changes which observation supplies the label as well as its age.

== Why the outcome scale and the signal source matter

Reanalysis of 64 existing reservoir pursuit streams (V41) gave sham-adjusted gains over freezing of 4.72 mm for slow and 32.95 mm for fast. Dividing each world's gain by its own mean frozen error before subtracting sham reversed the order to 21.80 and 3.44 percentage points. Frozen losses were 147.09 and 391.94 mm. These are two questions about the same trajectories.

In eight fresh neural fits with a recursive least-squares update (V46), all four contrasts were positive in every block of 32 trials. Slow and fast gains over freezing averaged 3.94 and 4.10 mm, or 4.98 and 5.13 mm above sham. Yet a fixed neural prior failed the all-recording criterion on four TUM RGB-D depth histories [6] under artificial playback changes (V49). The source clock advanced 50 or 150 ms per tick against a 100 ms sham. Omitting #text(style: "italic")[walking_xyz] moved both mean interactions below zero (−0.33 and −1.44 mm). Recorded depth was also the scoring signal. These data provide neither a physical intervention nor an independent hardware replication.

#pagebreak()
== Does matching matter at the same distribution of label ages?

The recent-window policy changes both the age and the identity of the selected label. To distinguish matching from the schedule of ages, we reuse the 20 previously studied pursuit blocks. This is a secondary intervention on known inputs, with a local comparison rule recorded before the new scores (9cd19fb). Only the written comparison was committed before scoring. The executable followed the results. We do not refit these networks.

Index the 64 streams of a block by $i$. At time $t$, let $s_i(t)$ be the endpoint selected by its own nearest rule. In a rotated branch, stream $i$ uses its own input and label at $s_((i+j) mod 64)(t)$ for $j$ in $\{1,17,32\}$. Each donor supplies only an index. Every label has matured. The assignment is a permutation at each tick, so even the empirical distribution of complete age schedules is identical. The cart cannot affect its target stream, which makes the paired replay possible.

Let $Y$ be mean loss across the three rotations. Every branch starts from the same stream-specific state at tick 64. Each active branch uses one update per tick. On the same streams and scale,
$ G = L - N = underbrace(L - Y, T) + underbrace(Y - N, M). $
$T$ compares borrowing a schedule with taking the latest example. $M$ measures the advantage of using one's own schedule over borrowing one.

#tab((1.4fr, .8fr, .8fr, 1.55fr, 1fr),
  [Target], [$T$], [$M$], [Block range of $M$], [$M>0$],
  [Sham],[+0.79],[+0.14],[−1.79 to 3.67],[9/20],
  [Half slow],[+0.81],[+0.98],[−0.66 to 2.38],[17/20],
  [Full slow],[−3.08],[+1.22],[0.34 to 1.99],[20/20],
  [Half fast],[−1.70],[−0.76],[−2.68 to 1.60],[5/20],
  [Full fast],[−2.46],[−0.54],[−2.64 to 2.07],[4/20])
#caption[*Matched label ages in pursuit.* Values in mm. Rotations share the same 20 training blocks. Self and latest replay differed from the archived per-stream losses by at most 0.00711 mm.]

*The joint matching test failed.* We required positive $M$ under sham and both full changes, testing each by a one-sided exact sign test over blocks with Bonferroni correction for three tests. Only full slowdown passed (adjusted $p = 0.00000286$). There, matching regained 1.22 mm against a borrowed schedule but still fell 1.86 mm short of latest. The small mean under sham does not establish equivalence.

Matching here includes dependence on the recipient's past, its gradients and the way a sequence of examples trains its model. A negative $T$ cannot be attributed to label age alone. Applying the same intervention when actions determine what the buffer contains would change its interpretation.

#pagebreak()
= Transfer to a plant that supplies its own labels

We committed the hover protocol and programs locally before scoring, after seeing pursuit. The target is a fixed altitude in open air. Unlike the pursuit cart, a controller here determines both the input and the noise scale of its next training example. The forecast network is replaced by an affine model so that an obsolete label admits an exact correction. This tests transfer of a prediction about sample choice across tasks and learners, not reuse of a trained policy.

== Plant, calibration and control

Let $z$ denote signed height error in metres, $v$ vertical speed in m/s, and $x$ the numerical speed clipped to $[-1,1]$. With $g=9.81$, time step $h=0.05$ s and brackets denoting clipping to the indicated interval, the dynamics are
$ u_t = [(g - 8 z_t - 4 v_t) / [a + b x_t]_(0.5)^(1.5)]_4^17, quad e_t = 1 + beta - 0.06 x_t + d_t, $
$ v_(t+1) = v_t + h (u_t e_t - g + xi_t), quad z_(t+1) = z_t + h v_(t+1). $

Each of 24 blocks fits $(a,b)$ by least squares on 96 uniform inputs in $[-1,1]$ with responses $1-0.06 x$ plus Gaussian noise of standard deviation 0.08. Each fit starts 32 trials with independent uniform draws of initial height error in ±0.25 m, speed in ±0.30 m/s and persistent offset $beta$ in ±0.06. Gaussian acceleration shocks $xi_t$ have mean zero and standard deviation 0.45 m/s². We pair initial states and the entire shock sequence across doses and policies within a trial. Observations of height and speed are exact.

The response to command $s$ first becomes available at tick $s+1$ as
$ y_s = ((v_(s+1) - v_s)/h + g)/u_s = e_s + xi_s/u_s. $
At tick $t$ an active learner selects $s < t$ and adds $0.22 (y_s - a - b x_s)(1,x_s)$ to its coefficients before control. Nearest minimizes $abs(x_t - x_s)$ with earliest ties. No update occurs at zero. All policies share the first 48 nominal commands and nearest updates. We clone the buffer, state and weights before tick 48. The efficiency increment then stays at zero or becomes $plus.minus 0.15$ or $plus.minus 0.30$. We average $1000 abs(z_(t+1))$ for ticks 48 through 127, with no exclusions.

== Five policies and one decision rule

Alongside $N$, $L$ and $F$, the capped rule $C$ searches only the last 12 labels. An oracle $O$ uses nearest on its own trajectory and adds the true increment to a selected pre-change label starting at tick 49. No other learner sees the increment. Every active policy takes 80 steps. The update budget excludes search time. The first post-switch update can only use nominal data. It occurs before the first changed response arrives. Frozen weights remain fixed while the controller observes and acts.

Average within each block first. Require negative $D$ at both full shifts and negative $Q$ in both directions. All four must pass one-sided exact sign tests against probability 0.5. The same family includes negative half-dose $D$, negative full-dose $G$, two-sided full-dose $B$, positive cap attenuation $H=(N-C)(d)-(N-C)(0)$, positive oracle benefit $R=N-O$ at both full shifts, and positive sham $G$. Bonferroni correction at 0.05 across 15 tests requires 19 of 24 strict signs, or 20 for doubled tails. Ties count against each direction. Pointwise 95% Student intervals describe means, not the sign probabilities under test.

#pagebreak()
= A wider disadvantage without a reversal

The full change in efficiency widened the gap against latest by 187.46 mm downward and 108.23 mm upward. Both full declines exceeded their paired half declines in every block. The primary transfer criterion passed. In contrast, the prediction that nearest would win under sham failed in every block. The latest rule already had an advantage before any benefit specific to the change could arise.

#tab((1.12fr, 1fr, 1fr, 1fr, 1fr, 1fr),
  [Efficiency], [Frozen], [Nearest], [Latest], [Capped], [Oracle],
  [Sham], [20.12], [13.79], [6.11], [11.79], [13.79],
  [−0.15], [192.66], [102.96], [15.11], [23.87], [21.28],
  [−0.30], [462.19], [225.86], [30.72], [41.75], [36.20],
  [+0.15], [141.45], [79.29], [12.86], [21.16], [18.83],
  [+0.30], [251.12], [136.68], [20.76], [31.06], [25.36])
#caption[*Table 2. Mean absolute height error in mm.* Lower is better. Each cell contains 768 trials from 24 independent fits. Within a row the nearest rule beats freezing even when it trails latest. The oracle receives information unavailable to a deployed controller.]

#tab((1.6fr, 1.65fr, 1.65fr),
  [Contrast], [Decrease in efficiency], [Increase in efficiency],
  [Full $D$], [−187.46 (−190.36, −184.57)], [−108.23 (−109.67, −106.80)],
  [Full minus half $Q$], [−107.29 (−109.79, −104.80)], [−49.48 (−50.96, −48.01)],
  [Half $D$], [−80.17 (−81.26, −79.09)], [−58.75 (−59.65, −57.85)],
  [Full $G$ vs latest], [−195.14 (−198.02, −192.26)], [−115.91 (−117.35, −114.48)],
  [Full $B$ vs frozen], [236.34 (233.22, 239.45)], [114.45 (112.74, 116.16)],
  [Cap attenuation $H$], [182.10 (179.22, 184.99)], [103.61 (102.02, 105.20)],
  [Oracle benefit $R$], [189.65 (186.77, 192.54)], [111.32 (109.80, 112.84)])
#caption[*Table 3. All 15 planned hover tests.* Entries are means and pointwise 95% intervals in mm. The first two rows are primary. Each cell has 24 of 24 signs in the displayed direction. Adjusted $p=8.94 times 10^(-7)$ except for two-sided $B$ ($1.79 times 10^(-6)$). Sham $G$ was −7.68 (−7.96, −7.40), with 0 of 24 positive and adjusted $p=1$.]

== What the controls rule out

#let trials = csv("results/trials.csv", row-type: dictionary)
#let memory(case, name) = {
  let rows = trials.filter(r => r.case == case)
  set text(size: 9.5pt, font: sans)
  block(width: 100%)[
    *#name* #h(1fr) Old labels per 80 steps
    #v(4pt)
    #for (arm, label, color) in (("N", "Nearest", rust), ("C", "Capped", muted), ("O", "Oracle", teal)) {
      let m = rows.map(r => int(r.at("old_" + arm))).sum() / rows.len()
      grid(columns: (42pt, 1fr, 32pt), align: horizon, [#label],
        block(width: 100%, height: 6pt, fill: rgb("#eaf0f2"),
          block(width: m / 80 * 100%, height: 6pt, fill: color)),
        align(right, str(calc.round(m, digits: 2))))
      v(3pt)
    }
  ]
}
#grid(columns: (1fr,1fr), gutter: 24pt, memory("down30", [−0.30]), memory("up30", [+0.30]))
#caption[*Figure 2. Two ways to reduce error.* The cap restricts which labels can enter an update. The oracle changes their values and still uses pre-change observations frequently. Bars span zero to 80 updates.]

Latest used one pre-change example by construction. Nearest drew on nominal responses for nearly half its updates even after a large shift. Thrust clipped on an average of 0.27 ticks for nearest at the full decrease and never at the full increase. Saturation cannot account for the upward result. Similar selection counts at half doses (39.40 and 40.12 for nearest) also show why counting old labels alone fails to predict the size of the loss.

The oracle recovered most of the loss despite frequent use of old examples. It still trailed latest by 5.49 and 4.59 mm on average. This residual and the sham deficit show that a stale efficiency offset cannot explain the entire difference.

#pagebreak()
= What can a correction establish?

*Proposition 2.* At the same pre-update weights and query, correcting a selected nominal response by the true shift $d$ changes the predicted efficiency at the query by $0.22 d (1 + x_s x_t)$. A perfect match in velocity cannot remove this discrepancy for a nonzero shift.

*Proof.* The response equals nominal efficiency plus the measured shock divided by the applied thrust. Adding $d$ preserves that residual at the stored command. The two coefficient increments differ by $0.22 d (1,x_s)$. Taking the inner product with $(1,x_t)$ proves the formula. At $x_s=x_t$ the multiplier is at least 0.22. For opposite clipped extremes the multiplier can be zero. #h(1fr) $square$

This identity holds before clipping the predicted efficiency. It gives no lower bound on height error. After the first correction, commands, noise scales and retrieved indices can differ. The oracle contrast measures the effect of making label correction available in the loop. It is neither a decomposition into independent causes nor a recipe for estimating an unknown change. In particular, adding a constant works because the simulator changes efficiency additively. A change in slope would require a different correction.

== Scope of the transfer claim

Pursuit and hover agree on the two large shifts. Only hover supports the stronger paired dose claim in both directions. The experiments change the learner, the plant, the label delay and the objective together. They cannot tell which change explains the different half-dose results. They also give no threshold between doses. The chosen affine predictor is correctly specified within each hover regime. Accurate velocity readings and short label delay favor latest. Correlated noise, intermittent measurements and recurring regimes could make past observations more informative.

The block tests describe new calibration and trial draws from these generators. They do not sample architectures, independently selected tasks or aircraft. Detection, latency and physical safety remain open. A useful next test would randomize the onset and allow an unprivileged learner to estimate a correction, then measure the price of false alarms under sham. For the present evidence the defensible claim is narrower. Continuing to learn can reduce control error while an unrestricted similarity search makes poor use of the available updates.

#heading(numbering: none, level: 2)[Evidence and reproducibility]
The hover design lock was #raw("3afebcb"). It was not externally registered. There were no changes to the protocol after scoring. Regeneration matched the archived evidence byte for byte. A separate scalar implementation checked the first trial of every block across all 25 branches. Maximum loss disagreement was below $10^(-7)$ mm. The accompanying archive provides seeds, code, trial outcomes, block contrasts, tests and the earlier study identifiers.

#heading(numbering: none, level: 2)[References]
#set text(size: 9.2pt)
#set par(leading: .43em, spacing: .43em, justify: false)
#let cite(i,body) = grid(columns: (18pt,1fr), [\[#i\]], body)
#cite(1)[Abuduweili A, Liu C. Online model adaptation with feedforward compensation. _CoRL_, PMLR 229, 3687–3709 (2023).]
#cite(2)[Zhang S, Sutton RS. A deeper look at experience replay. arXiv:1712.01275 (2017).]
#cite(3)[Fedus W et al. Revisiting fundamentals of experience replay. _ICML_, PMLR 119, 3061–3071 (2020).]
#cite(4)[Zhao H et al. On pitfalls of test-time adaptation. _ICML_, PMLR 202, 42058–42080 (2023).]
#cite(5)[Kumar A, Fu Z, Pathak D, Malik J. RMA: Rapid motor adaptation for legged robots. _Robotics: Science and Systems XVII_ (2021). doi:10.15607/RSS.2021.XVII.011.]
#cite(6)[Sturm J et al. A benchmark for the evaluation of RGB-D SLAM systems. _IROS_, 573–580 (2012). doi:10.1109/IROS.2012.6385773.]
