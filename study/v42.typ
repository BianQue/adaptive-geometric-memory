#import "paper_style.typ": data, caption
= What does guaranteed recovery cost?

V42 reused the 75 V34 laser windows after we knew their recovery results. Admitting four sectors per tick guaranteed a first complete map by tick seven. Yet 1,985 of 3,255 decisions delivered on time differed from the decision on the simultaneous fresh scan. Including the initial stops raised disagreement to 3,530 of 4,800 demands.

== The same query at every deadline

At each recorded pose we asked which of sectors 13 through 18 had the longest clear prefix over the first 60 radial bins of 5 cm. We stopped the prefix where squared clearance fell below 25 bins². Ties favored the centre, then the smaller index. A zero maximum meant stop. A miss repeated the previous sector or stop, initially stop. Commands never changed the scan. The reference used the current scan without a budget.

Each width replaced successive sectors after the initial scan. We kept partial builds in index order and required all 32 profiles to match the admitted inputs before delivery. Every row used the same 16 ticks per window and all four rotations of 6, 9, 7 and 10 builds. The 300 schedules repeat observations.

#data(([Width], [Age], [Error], [Misses], [No delivery], [Sent ≠ fresh], [Issued ≠ fresh]),
[1], [6.17], [1.53], [1,052], [0], [2,480], [3,532],
[2], [4.84], [1.47], [1,118], [0], [2,358], [3,476],
[4], [2.84], [1.34], [1,545], [0], [1,985], [3,530],
[6], [1.89], [1.22], [1,694], [0], [1,747], [3,441],
[8], [1.34], [1.11], [3,611], [0], [579], [3,526],
[16], [0.47], [0.70], [4,786], [289], [0], [4,766],
[32], [0], [0], [4,793], [294], [0], [4,788])
#caption[*Age and error include misses.* Age averages ticks since observation over 153,600 sector inputs. Error averages absolute differences in capped squared clearance over their 161 cells each. No delivery counts schedules. Sent counts disagreements among 4,800 minus misses. Issued includes every fallback.]

== Fresh inputs can still leave a stale command

At width four, 120,616 input bins differed from fresh and age reached seven ticks. Even an instantaneous response to admitted inputs would disagree on 2,652 of 4,800 ticks. The profile error averages over many cells at the cap. Fresh profiles reached 25 in 94.6% of cells. The best fresh prefix reached 60 in 2,872 decisions and tied in 2,800. Even below 60, issued decisions disagreed on 1,644 of 1,928 ticks.

The cumulative service bound covered widths one through six here. Width eight recovered in all 300 schedules without that guarantee. It used all capacity on 4,331 ticks. Its misses comprised 1,761 initial stops and 1,850 later repeats, of which 1,186 disagreed. With constant service of eight, only 336 of 1,200 demands missed and 783 disagreed.

Full admission gave zero input error. It delivered just seven times. Of 13 later repeats, eight disagreed and the longest hold lasted five ticks. At width four or 32, rollback discarded every partial build. Both missed all 4,800 deadlines and always issued stop.

Rebuilding only the six requested profiles fit even the smallest budget and matched fresh on all 4,800 demands. This works because the query is fixed and local. It supplies no complete map. These are build counts and steering choices, with no measured latency or physical trajectory.
