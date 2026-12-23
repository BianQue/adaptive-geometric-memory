#import "paper_style.typ": data, caption

= Exploration at equal sensing cost

V52 tested six previously unused TUM Freiburg 1 recordings [3]: xyz, rpy, 360, desk2, floor and room. All six met the criteria fixed before scoring. Each run started with one full frame. For the next 400 frames, each policy chose 24 of 192 tiles before seeing the image. Only these observations updated its own cache and training history. The uniform variants chose the top 20 or 16 predictions, then sampled the remaining slots without replacement from the other tiles. The guard chose the oldest 12 first, then the best remaining 12.

#data(([Policy], [Loss], [Last 200], [Peak age], [Age ≥ 32]),
[Greedy 24],[.19936],[.20557],[115],[6.88%],
[Greedy 20 + uniform 4],[.19955],[.20606],[188],[4.93%],
[Greedy 16 + uniform 8],[.20308],[.20846],[146],[2.39%],
[Oldest 12 + greedy 12],[.19351],[.19788],[14],[0%],
[Cyclic 24],[.20002],[.20454],[7],[0%],
[Random 24],[.25329],[.25888],[86],[1.29%])
#caption[*Table 3. Full-cache reconstruction after refresh.* Loss and the fraction of cache entries aged at least 32 frames average eight seeds per stochastic policy within each recording, then weight recordings equally. Peak age is the maximum across runs. Every tile received at least one refresh in every run.]

The primary test required 16 + 8 to beat both greedy and cyclic on every recording. It beat greedy on three, cyclic on two and both only on floor. Its excess mean loss was .00372 against greedy and .00306 against cyclic. Omitting one recording at a time gave ranges of .00232 to .00505 and .00213 to .00395 respectively. These ranges describe sensitivity to the six recordings. Seeds and frames do not add independent recordings.

With eight uniform slots, fewer tiles were stale on average, but one waited 146 frames. With four, the longest wait was 188. The guard had the lowest mean loss and beat cyclic on all six recordings. It lost to greedy on rpy and 360. This comparison was descriptive. Unlike the fixed-cache probe, each refresh here changes both the image and future supervision, so the result cannot isolate label selection.
