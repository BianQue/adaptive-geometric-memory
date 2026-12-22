#import "paper_style.typ": data, caption
= Does the reservoir gain transfer to pursuit?

Continued fitting of a recurrent predictor helped the gantry in one speed assignment. In pursuit, a simulated cart tracked a moving target more closely when the reservoir kept learning. Much of that benefit also appeared when the target dynamics stayed the same. Only the faster target showed a clear additional gain.

== A common start with noisy position measurements

A target moved along a line toward a new random waypoint every 1.2 seconds. Its acceleration depended on distance and velocity, with a limit of 6 m/s². Every 0.1 seconds the cart observed target position with independent Gaussian noise of standard deviation 18 mm. The cart used its own position and velocity to request acceleration up to 4 m/s² in either direction. Its actuator closed 35% of the gap to that request per step.

For each of 64 independent seeds, all carts followed the current measurement for 64 steps while the predictors learned. We then slowed or accelerated the target's response to its waypoints, or kept it unchanged in sham. Each seed supplied the same waypoints and noise in all three cases. The cart began following a forecast four steps ahead. We measured mean absolute separation over the next 128 steps.

We paired continued fitting with weights frozen just before the switch. Both carts kept receiving measurements, updating lag or recurrent state and correcting their own motion. We used recursive least squares (RLS), segmented regression and the 16-unit reservoir from the gantry. We trained a new reservoir readout on 16 separate nominal trajectories. Only the readout could adapt.

#data(([Predictor], [Sham], [Slow], [Fast], [Slow less sham], [Fast less sham]),
[RLS], [−41.9], [19.0], [7.7], [60.9], [49.6],
[Segmented], [−15.4], [17.7], [6.8], [33.0], [22.1],
[Reservoir], [55.5], [60.2], [88.4], [4.7], [33.0])
#caption[*Mean reduction in separation, mm.* Positive values favor continued fitting. We subtracted each seed's sham gain before averaging the last two columns. A negative sham gain can make this difference large even when the direct benefit is uncertain.]

== Why the slow case matters

The reservoir reduced mean separation from 147.1 to 86.9 mm in slow pursuit and from 391.9 to 303.5 mm in fast pursuit. After sham subtraction, the paired 95% intervals were −31.7 to 41.2 mm and 16.2 to 49.7 mm, respectively.

Before testing, we required positive lower bounds for both shifts, before and after sham subtraction. We used one-sided paired Student bounds across seeds with a Bonferroni threshold of $0.05/12$. The reservoir's direct lower bounds were 34.9 and 38.5 mm. After subtraction they were −45.0 and 10.2 mm. RLS and segmented regression both missed the direct bound in fast pursuit. No family met all four requirements. The slow result leaves open how much refitting helped specifically because the target changed.
