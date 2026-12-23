#import "paper_style.typ": data, caption
= Does the effect survive recorded depth inputs?

We kept the original neural prior and update rule. We replaced the simulated target with a scalar derived from four TUM RGB-D recordings [16]. The input is the median valid depth in the central 80 × 80 pixels minus the initial median, expressed in metres. An empty patch would retain its last value. A surface moving through this patch can change the signal without any change in camera motion. The score measures tracking of the reported depth, not the pose of a known object.

== Shared history, altered playback

At each 100 ms cart step we selected the most recent depth frame at or before the requested recording time. Through step 63 all branches saw the same frames. We then advanced source time by 50, 100 or 150 ms per cart step, scoring 80 more steps. This intervention changes the sampled signal and the segment of the recording being visited. It does not simulate a physical change in object velocity. Sensing is exogenous. Only the simulated cart closes the feedback loop.

#data(([Recording],[Sham],[Slow],[Fast],[Slow less sham],[Fast less sham]),
[Walking static],[6.88],[6.48],[−0.65],[−0.40],[−7.54],
[Walking xyz],[−33.87],[71.51],[59.49],[105.39],[93.36],
[Sitting static],[2.16],[2.01],[1.81],[−0.15],[−0.35],
[Sitting xyz],[−0.01],[−0.44],[3.56],[−0.42],[3.57],
[Mean],[−6.21],[19.89],[16.05],[26.10],[22.26])
#caption[*Reduction in tracking error in mm from continued fitting.* Positive values favor updating. The first three columns compare with freezing within the same playback. Each movie contributes equally. No frame-level uncertainty intervals are used.]

All four recordings covered the requested 18.3 seconds. Across 1,728 reads, 0 patches lacked valid depth and 7 requests reused the previous frame within the same playback. Maximum source-frame age was 68.0 ms. We verified frame ordering, forecasts and actuator histories separately.

Direct gains were positive on 3/4 slow and 3/4 fast recordings. The corresponding interactions were positive on 1/4 and 2/4. We required strictly positive direct and interaction effects on every recording for both clocks. Transfer failed. In walking xyz alone, the nominal update cost 33.87 mm, inflating the interactions relative to the direct benefits. Walking static instead showed a nominal benefit of 6.88 mm and a loss under fast playback.

A post hoc influence check shows that the mean is fragile. Omitting walking xyz changes the two mean interactions from +26.10 and +22.26 mm to −0.33 and −1.44 mm. In that recording, 121 of 240 scored depth offsets exceeded the predictor’s ±1.5 m output range. The continuing forecast hit the limit 138 times. This is a mismatch in operating range, not proof that clipping caused the interaction. The primary test retains all four recordings.

== Why the negative test matters

The eight successful refits establish repeatability within the simulated target family. Changing the source of the signals changes that conclusion. These four movies were familiar from earlier mapping studies. This probe supplies neither an independent site sample nor a sensor that responds to the cart. An external test would need a separately acquired, action-dependent stream and a task outcome scored independently of the training measurement.
