#import "paper_style.typ": data, caption
= Bounding motion without listing every cache

A cell outside an outer bound is unreachable under the model. For that test we can forget which tags occurred together, provided we keep the held command and account for how each repair affects the next one.

== A product of tag sets

*Proposition (sound tag propagation).* At each pair $(x,h)$ store a set of possible tags per slot, including the empty symbol when possible. Their Cartesian product is a box. Suppose the view, integer budget $b >= 0$ and scan order are known at the pair and tick. Repair the first $b$ mismatches, or all if fewer. The following update contains every reachable triple.

*Proof.* Within the box, a slot must be dirty if its set excludes the observed bit. It can be dirty if it admits a different tag. The two counts bound the number of mismatches. Every intermediate count is attainable because optional mismatches can be chosen independently. Branch to delivery if the lower count is at most $b$, with the entire view as the new cache. Branch to a miss if the upper count exceeds $b$.

For a miss, let $[l,r]$ count possible mismatches strictly before a slot in this branch's order. Let $s$ be the maximum strictly after it. Retain each allowed wrong tag if $r >= b$: earlier repairs can exhaust the budget. Include the observed bit if either of these conditions holds:

- It was allowed already and $r+s>b$.
- A wrong tag was possible, $l<b$ and $min(r,b-1)+1+s>b$.

The second test uses the largest prefix that still permits repair here. Both tests require enough total work for a miss. These cases exhaust the possible outputs slot by slot. Issue the new plan on delivery and $h$ on a miss. Apply every disturbance and union slot sets only at equal successor positions *and issued commands*. Each concrete successor therefore survives. Induction from the initial singleton proves containment. Allowing both commands unconditionally contains this projection in turn.

== How much does the cache rule exclude?

Alongside the ring we tested a $61 times 59$ torus for 28 ticks. A seven by seven view, 14 repairs and a scan that reverses with position and time govern a choice of four directions. Seven shocks give $5^7$ histories. An independent count recursion checked each layer against exact propagation.

#data(([Case], [Exact], [Mask missed], [Mask extra], [Blind extra], [Box extra], [Peak exact / box]),
[Ring 2],[137],[43],[23],[81],[7],[57 / 32],
[Ring 3],[161],[61],[16],[57],[5],[66 / 34],
[Ring 4],[127],[53],[1],[91],[10],[36 / 21],
[Grid],[9,250],[5,515],[1,914],[13,997],[3,236],[8,735 / 3,613])
#caption[*Position counts summed over ticks.* The mask forces nominal delivery. Blind permits either outcome. Neither blind nor box missed a triple. Peaks count records in one layer, a triple or a box, respectively.]

The boxes removed 77% to 91% of blind extras, above the locally locked 25% in every case. For $W$ slots the scan takes linear work per pair with a fixed tag alphabet. Yet the grid boxes represented over $5 times 10^16$ triple occurrences against 37,623 reachable ones. A cell inside the bound still needs a witness. Hidden scheduler state requires a richer model.
