#import "paper_style.typ": data, caption
= Does refitting help beyond a common approach?

In V35, all three new predictors placed more loads than constant velocity when each controlled the gantry from the start. Only the recurrent predictor showed a clear gain from continued fitting in one speed assignment. None met the prespecified criterion across both assignments.

== One driver, three alternative forecasts

On 48 fresh layouts, discounted autoregression drove every paired arm through tick $S$, sampled between 11 and 30. Each candidate learned from the same local views. In A the first shelf sped up and the second slowed down. B exchanged the rates. Sham kept both speeds unchanged. At $S+1$ each candidate took over with either continued fitting or parameters frozen at $S$. Both branches kept sensing, updating lag or hidden state and replanning for up to 60 steps. Only the intervention used $S$. We retained early failures in the 100-tick endpoint. In sham, A and B, respectively, 39, 39 and 40 layouts allowed a decision at handover.

Recursive least squares (RLS) discounted past observations by 0.95 per fitted transition. A segmented regression restarted when accumulated excess absolute forecast error reached 2.5 cells. It restarted only once after the sham trigger, eight times in A and twice in B. A 16-unit recurrent reservoir used fixed random connections. We trained its linear readout on 16 separate unchanged layouts and updated only that readout online. Freezing the readout preserved recurrent responses to new observations.

#data(([Predictor], [Sham], [A], [B], [A contacts], [B contacts]),
[Discounted AR], [13 / 11], [12 / 9], [12 / 14], [30 / 35], [34 / 31],
[RLS], [18 / 14], [10 / 10], [14 / 15], [32 / 35], [32 / 29],
[Segmented], [19 / 13], [12 / 11], [14 / 13], [28 / 34], [31 / 31],
[Reservoir], [23 / 25], [16 / 13], [27 / 17], [26 / 33], [18 / 24])
#caption[*Continued / frozen counts out of 48.* The first three columns give placements. In A and B, the remaining layouts after placements and contacts timed out. Reservoir timeouts were 6 / 2 in A and 3 / 7 in B.]

== A gain confined to one assignment

In B, continued reservoir fitting gained ten placements and lost none on discordant layouts. Its advantage was 20.8 percentage points (paired 95% interval 10.4 to 33.3). In A it gained ten and lost seven, a difference of 6.3 points (−10.4 to 22.9). Subtracting the sham difference gave 25.0 points in B and 10.4 in A.

We required positive lower bounds both before and after sham subtraction in each assignment, with no increase in observed contacts. We resampled whole layouts 10,000 times and used the $0.05/12$ quantile for each of twelve directional bounds across the three new predictors. These percentile bounds are approximate. For the reservoir they were 6.25 and zero points in B, and −16.7 and −18.8 in A, respectively. Zero missed the strict criterion.

With control from tick zero, RLS, segmented regression and the reservoir placed 12, 11 and 20 loads in A and 15, 16 and 28 in B. Velocity placed one and zero. Those comparisons include different approaches to the shelves. They cannot attribute the advantage to learning after the switch.
