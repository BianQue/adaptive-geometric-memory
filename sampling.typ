#import "paper_style.typ": *
#let title = "Observation Age and Reconstruction Error in Recorded Depth Streams"
#set document(title:title,author:"Research draft")
#show: body => paper(title,body)

We test whether a feedback rule that chooses *what to observe* can maintain a depth image. SampleDepth [1] predicts sampling masks for depth completion. We instead use latest observed values, without a completion network, and test starvation under a simple budget. Age bounds [2] concern freshness, not reconstruction accuracy.

V28 initialized all 192 tiles, each 40 × 40 pixels, then requested 24 distinct tiles before seeing the next frame. The policy receives only these samples. A separate scorer sees the whole frame. Valid depth incurs absolute error capped at 500 mm and divided by 500; a validity mismatch costs one, two missing values zero. A ridge fit predicts tile loss from age, innovation per elapsed frame, neighbour innovation, missing fraction and an age interaction using revealed residuals and discount 0.95. The baseline cycles in row order. Oldest-first ties make it identical to cycling. Each TUM movie [3] contributes 160 frames; eight Washington scenes [4] contribute 96 each. These are prerecorded views, not action-dependent sensor trajectories.

#data(([Recording],[V28 cycle],[Greedy],[V31 cycle],[Greedy],[Guard],[Lottery]),
[Walking static],[.11011],[.11990],[.11075],[.11095],[.10558],[.11922],
[Walking xyz],[.16558],[.16570],[.19167],[.16777],[.17910],[.20524],
[Sitting static],[.09482],[.10546],[.09387],[.09962],[.09385],[.10299],
[Sitting xyz],[.09737],[.29665],[.12335],[.12304],[.11979],[.13520])
#caption[*Table 1. Mean normalized loss, lower is better.* V28 used frames 0–159; V31 reset at frame 160 and used frames 160–319 of the same recordings. Lottery replaces the learned remainder by random sampling.]

Greedy failed the 5% gate on all four recordings. On sitting xyz, 123 of 192 tiles were never refreshed after initialization. Washington means were .252822 greedy versus .251610 cyclic, weighting each scene equally. Across 120 movie-policy combinations, a uniform 24-tile scoring sample differed from the full score by .003435 on average in absolute value (maximum .010138). It did not guide selection.

V31 reserved 12 slots for the oldest tiles. While a tile waits, each of those selected leaves the set ahead of it; at most 191 competitors can precede it. Thus maximum post-refresh age is 15. The observed maximum was 14, versus 158 for greedy and seven for cycling. No suffix arm left a tile permanently unvisited. Guard beat cycling on all four suffixes but lost to greedy on walking xyz: validity mismatches fell 0.80 points while capped valid-only error rose 19.96 mm. The joint test failed. The .000021 gain over cycling on sitting static came from missingness, despite worse valid-only error.

== References
#set text(size:8.6pt)
#ref(1)[Shomer A., Avidan S. Prior based Sampling for Adaptive LiDAR. arXiv:2304.07099.]
#ref(2)[Yates R. D. et al. Age of Information: An Introduction and Survey. IEEE JSAC (2021). doi:10.1109/JSAC.2021.3065072.]
#ref(3)[Sturm J. et al. A benchmark for the evaluation of RGB-D SLAM systems. IROS (2012). doi:10.1109/IROS.2012.6385773.]
#ref(4)[Lai K., Bo L., Ren X., Fox D. A Large-Scale Hierarchical Multi-View RGB-D Object Dataset. ICRA (2011). Washington RGB-D Scenes v1.]
