#import "paper_style.typ": *
#let title = "Supplement to When Computation and Motion Interact"
#set document(title:title,author:"Research draft")
#show: body => paper(title,body)

= Direct extraction and receipt timing

All stages below are medians of ten trial medians in microseconds. The range is the minimum and maximum trial median end-to-end latency in milliseconds. Validation includes computing the crop bounds, local preparation or comparing tile contents. Update includes transform calls, copying changed tiles and cache maintenance. Assembly produces a contiguous square without materializing the full map. Query includes action choice and the field digest. Generation, scheduling and transport are measured separately. Stage medians need not sum to the median response.

#data(([Radius and rule],[Range, ms],[Validate],[Update],[Assemble],[Query]),
[3 local],[0.92–1.07],[2.6],[105.8],[1.6],[29.7],
[3 commit],[3.35–5.10],[127.0],[2696.2],[4.0],[34.6],
[3 rollback],[3.14–4.63],[112.2],[2417.6],[3.8],[30.8],
[3 demand],[1.25–1.40],[35.3],[393.4],[4.2],[32.6],
[40 local],[1.27–1.51],[3.0],[451.1],[4.2],[42.3],
[40 commit],[3.27–5.32],[130.5],[2888.2],[10.2],[39.8],
[40 rollback],[3.52–5.95],[129.7],[2561.2],[10.2],[38.2],
[40 demand],[2.04–2.47],[61.5],[1224.7],[9.6],[35.2],
[80 local],[2.02–2.66],[3.0],[1158.6],[6.0],[61.1],
[80 commit],[3.47–5.97],[167.3],[3189.1],[19.6],[57.8],
[80 rollback],[3.32–4.97],[115.4],[2836.2],[19.7],[59.8],
[80 demand],[2.95–4.29],[121.7],[2331.4],[18.9],[54.9])
#caption[*Direct extraction, V53.* No reply was late. All methods followed the same poses within layout and radius. Even the smallest paired difference in trial medians favored local rebuilding. Demand maintains only tiles intersecting the output and validates their halos before use.]

The Windows host had 32 logical processors. Whole-host utilization was 18.6% before timing and 13.1% to 34.6% across trials. Other work was not excluded. Repeated measurements characterize this implementation and workload, not an optimal tile size. The randomized comparisons are within this run. Comparing old and new medians across runs cannot isolate the time cost of the removed copies.

== Study map

V7 and V11 distinguish forced losses from map-induced losses. V12–15 cover partial service and first returns. V34 and V42 cover recovery and admission widths. V38–40 condition on fixed delivery masks. V45 gives the exact ring and V51 its conservative extension. V8, V29–32, V36 and V48 test timing, with V53 the revised direct comparison. The next sections preserve the original controls. Numbered references follow the article.

#pagebreak()
#include "v42.typ"

#pagebreak()
= What recovery does and does not control

== A mechanical consequence of a changed command

Consider the free part of an observed trajectory. Replay its *recorded proposals*, including those withheld, through a second free integrator with the same initial state. Let $e_i$ indicate that the issued command actually differs from the proposal. The difference per axis has magnitude at most $2e_i$. With mass one, damping 20 and normalized force 20, a free substep of length $h=0.01$ s has
$ v' = rho v + (1-rho)u, quad x'=x+h v', quad rho=1/(1+20h). $
Differences obey the same equation, so after $k$ ticks the velocity difference in infinity norm is at most
$ 2(1-rho^10) sum_(i=0)^(k-1) rho^(10(k-1-i)) e_i. $
Every substep input has nonnegative velocity weights whose infinite sum is one. Summing over position updates gives each changed ten-substep command at most $2 times 10h=0.2$ m of position error per axis. Thus the peak position gap through tick $k$ is bounded by $0.2 sum_(i<k) e_i$ metres. For an isolated run starting at a common state, a service bound on misses also bounds this sum. A single successful delivery need not erase accumulated position error.

#data(([V11 schedule],[Write rule],[Peak gap (m)],[Upper bound (m)]),
[Clustered],[Commit],[0.100],[0.200],
[Clustered],[Rollback],[0.795],[1.800],
[Spaced],[Commit],[0.200],[0.800],
[Spaced],[Rollback],[0.100],[0.400])
#caption[*Table 3. Free response, post hoc.* Medians across 128 layouts per row. The first contact tick is excluded. An analytic replay checked 45,498 noncontact ticks in 768 full-validator runs including intact controls. Different runs have different lengths.]

The reference has no contacts and never recomputes its plan at the displaced position. A clean feedback policy could pick a different ray after a one-cell shift. The calculation therefore bounds a component of the control response, not the trajectory of a robot that received every command. An observed reversal in contact ordering remains an experimental finding.

== Why a camera invalidates the constant-arrival premise

With constant edit tag, the map can acquire at most three additional dirty planes per boundary from motion and gate updates. A camera can change visible cells on more planes at once. We tested this directly by counting current demand minus preceding residual work. This net increase is a lower bound on new work when previous items may vanish. If it exceeds three, the premise fails; a smaller value cannot prove the premise. We test the service assumption directly in a camera and separately impose a verifiable input envelope on laser scans.

#pagebreak()
= Feedback against a replanning reference

The free input comparison isolates a mechanism. Can a similar bound compare two controllers that both replan? In a retrospective analysis of the V11 full-validation traces (V38–40), use the intact trajectory of each layout as the reference. Its controller acts on its own positions. For the perturbed controller fix the recorded delivery mask, not the proposals. Start with the same velocity and any initial position within 1 mm on each axis of the nominal start. The uncertain controller replans at its own rounded pose on delivered ticks and holds its preceding action otherwise. We stop comparison before either archived contact or terminal truncation. For another starting point the statement only covers its contact-free prefix, within the map domain.

== Reachable decisions

Write $a=rho^10$ and $g=0.05(1-a)$. A free tick maps $(x,v)$ to
$ (x+g v+(0.1-g)u, quad a v+(1-a)u). $
All coefficients are nonnegative. Enclose positions, velocities and held commands componentwise. At delivery take all rounded cells whose rounding regions meet the position box, including both cells at ties. Evaluating the planner on this set bounds the next command. If it contains more than 64 cells or leaves the map, use the full command range. An ambiguity-only comparator uses the full range whenever two cells are possible. Applying the affine map to extrema encloses every free successor by induction. The largest possible componentwise displacement from the nominal position is an upper bound for the current tick, not a bound on later contact probability.

A tighter construction retains separate histories. Given a fixed sequence of commands, $x_t$ is a translation of the initial offset and $v_t$ is fixed. Intersect the offset box with each rounded cell translated back to the start. Keep its command and propagate the translation. If all feasible cells give the same command, no split is needed because the union of their intersections covers the incoming box. This last rule does not merge unrelated histories. Beyond 128 histories or outside the map we revert to the interval result. We include ties and small numerical padding; these are floating-point checks, not machine-certified interval arithmetic.

#data(([Edits / writes],[Exposed ticks],[Actually close],[Ambiguity],[Cell box],[Split],[Skip equal]),
[Cluster / keep],[4,705],[4,666],[44],[183],[256],[1,033],
[Cluster / rollback],[2,139],[1,089],[69],[101],[191],[289],
[Spaced / keep],[7,011],[5,712],[59],[426],[731],[1,513],
[Spaced / rollback],[7,297],[7,259],[47],[499],[897],[1,973])
#caption[*Table 3b. Ticks within 10 cm in infinity norm.* Count from the first miss on each common prefix. Actually close uses the recorded start; the four right columns require an upper bound for the uncertain start. Ticks are not replicates.]

The centre trajectories passed containment checks. In clustered commit, skipping identical commands increased coverage from 183 to 1,033 of 4,666 close ticks. Neither split rule certified half of the close ticks in both clustered arms. Long-horizon usefulness remains limited by distinct action histories and the fallback. Fixing the mask leaves a further problem open: an altered path can itself generate a different workload.

#pagebreak()
= Two attempts to transfer the mechanism

== First returns in a moving camera

In V14 the camera moves with the sphere. At each of 18 forward planes, uniformly spaced rays with transverse slopes between −1 and 1 stop at their first occupied cell. Only these endpoints enter the new map. Unseen space is marked free. The simulation has feedback through position, but lacks calibrated noise, fusion and hardware scheduling. No remote edits are injected.

#data(([Ray grid],[Versions],[Net above 3],[Longest miss run],[Contacts],[Goals]),
[17 × 17],[One],[1,103 / 2,422],[25],[48],[16],
[17 × 17],[Two],[926 / 2,753],[18],[39],[25],
[33 × 33],[One],[1,033 / 2,038],[16],[54],[10],
[33 × 33],[Two],[1,033 / 2,072],[18],[55],[9])
#caption[*Table 4. Front service at four transforms per tick.* Each row covers 64 layouts. Net increase reached ten. A run of 25 misses is consistent with the failure of the premise for the 19-tick bound.]

The primary 33 × 33 difference was +1.56 points (−3.13 to 7.81). The second slot supplied just 101 older hits, compared with 1,100 at the lower resolution. On fixed trajectories of the unrestricted 33 × 33 controller, all 1,890 older hits at low resolution and 71 of 90 at high resolution were empty planes. Charging a transform for a constant field makes a second slot artificially valuable.

V15 therefore shared an immutable empty field, both avoiding that charge and leaving nonempty histories intact. On 64 new layouts the low-resolution contact counts went from 44 versus 39 to 23 versus 23 (one versus two versions). The primary high-resolution shared comparison was 42 versus 39; two minus one was −4.69 points (−10.94 to 0). It failed the strict bound. The data do not separate saved transforms from saved storage slots.

== Timing in the feedback loop

In V8 we timed geometry and choice within the same 100 ms simulated cycle, retaining writes. The first query was free. These slices are artificial CPU allocations. None includes observation, scheduling or integration. The six conditions were randomized within each layout and slice over five passes.

#data(([Slice],[Clean],[Clustered],[Spaced],[Spaced minus clustered, points]),
[70 µs],[96],[108],[141],[+10.31 (2.81, 17.81)],
[100 µs],[82],[85],[102],[+5.31 (−0.94, 11.88)],
[130 µs],[49],[48],[50],[+0.63 (−3.75, 4.69)],
[1,000 µs],[25],[25],[25],[0 (0, 0)])
#caption[*Table 5. Full validation.* Contacts in 64 paired layouts × five passes, resampling layouts after averaging their repeats. The prespecified 100 µs contrast failed.]

At 100 µs the five contrasts ranged from −4.69 to +15.63 points. In the spaced arm, 2,476 of 3,182 transitions and 1,057 of 13,435 stable boundaries missed; 1,623 of 3,533 misses changed force. Tag changes were neither necessary nor sufficient for actual lateness. The positive 70 µs result cannot replace the primary test.

#pagebreak()
= Do recorded cameras supply the disturbance?

Four Freiburg 3 depth streams [10] supplied consecutive frames. We used walking and sitting, each with static and moving (xyz) camera, in nonoverlapping chronological blocks. We replayed observations without pacing or a queue. Each budget was the gap from the current depth timestamp to the next, in integer microseconds. A measured call strictly longer than the gap withheld the movement but retained completed work. This is a replay rule, not evidence that a deployed camera has the same deadline. The virtual cursor never changes the recording.

== Natural inputs and a matched intervention

V29 used frames 0–159, initializing on the first and scoring 158 calls per recording. Zero or depth at most 2 m blocked an image pixel. We queried squared distances capped at 256 on the central 160 × 160 pixels. Expanding by 16 pixels gives an exact dependency region. A cursor moved one pixel per axis toward the first maximum in row order, or stayed on a miss. Maxima tied at the cap, so the tie rule matters. Thresholding, map work and choice were timed; PNG decoding, cursor motion and validation were excluded. Full, cropped, tiled and unconditional rebuild implementations agreed against an independent nearest-neighbour reference. With five repeats there were zero pure exterior changes and zero stable answer fields in 632 distinct transitions. Full validation and unconditional rebuild each missed four times per pass; crop never missed and tiling missed once across passes. This shows an area cost, with no identification of an exterior-only effect.

V30 used frames 160–319. For each transition independently we initialized memory either with the current image or with its entire halo current and its exterior from the preceding frame. The query was always the same current image. Both used the same cursor pre-state from an always-delivered path. We permuted eight calls per tick over three passes. This intervention manufactures the missing exposure. It does not estimate its prevalence.

#data(([V30 recording],[Eligible],[Only stale history late],[Changed steps],[Passes meeting rule]),
[Walking static],[158],[1],[0],[0 / 3],
[Walking xyz],[158],[2],[2],[3 / 3],
[Sitting static],[158],[2],[2],[3 / 3],
[Sitting xyz],[158],[2],[2],[3 / 3])
#caption[*Table 6. Full-field history intervention.* Counts per pass. Of 632 transitions, 476 allowed a move. The primary required a changed step in at least two passes on every recording.]

The seven losses occurred at 5.884–7.879 ms intervals. At frame 288 of walking static, target and cursor were both zero, so the missing delivery did nothing. Full median latency rose from 0.150 to 14.574 ms across the calls. Rebuild missed the same seven intervals in both arms per pass. Cropping and tiling missed none. All calls met a fixed 33.333333 ms budget. The effect is sensitive to timestamp gaps and cache initialization, and the four-recording criterion failed.

#pagebreak()
= Incremental occupancy in three dimensions

V32 allows ordinary local edits while intervening on additional remote work. Frames 320–639 provided 318 transitions per recording. We projected depth endpoints to a camera-relative $80 times 60 times 64$ lattice of 5 cm cells, focal length 525 pixels, principal point (319.5, 239.5), no fusion. Invalid and out-of-volume points are dropped. A cell is blocked if any occupied centre is within two cells. A Rust implementation increments or decrements integer support counts on the spherical stencil for each changed occupancy bit. Full and local binary dilation are independent rebuilds.

At each pre-state the probe selects a free member of its clipped 3 × 3 × 3 neighbourhood nearest a waypoint, breaking ties by flat index. It starts at (40,30,12); targets alternate every 80 ticks between (60,40,44) and (20,20,44). A miss or no free option means stay. Every contributor lies within three cells per axis of the pre-state. In a paired call, advance only the preceding exterior to current occupancy before timing, preparing consistent counts. Thus the same incremental code handles the same local edits without exterior deltas. The continuous full call and its pair start at the same probe position; only the former feeds the next pair. The hypothetical setup is uncharged. Both calls copy counts, project depth, update and decide. Full and local rebuilds follow their own trajectories. All queries agreed with independent checks.

#image("volume_results/histories.svg",width:99%)
#caption[*Figure 2. Call durations and recorded intervals on one Windows host.* Logarithmic bins. Left, the V30 full-field hit and forced rebuild. Right, V32 all incremental calls versus pre-advanced exterior. Timestamp gaps are replay budgets, not measured task releases.]

Of 1,272 transitions per pass, 449 changed both the local cube and exterior. Of these, 273 proposed movement. A separate diagnostic compared the previous and current maps at fixed pose and waypoint: 359 touched the exact stencil union, 324 changed query bits and 109 changed the proposal. These are different definitions of exposure. The median full-minus-paired difference on mixed calls was 87.9 µs (1,085 of 1,347 positive). By randomized call order it was 115 µs when full came first and 59 µs otherwise. Cache warmth and excluded setup limit interpretation.

Neither incremental arm missed once. Minimum slack was 4.799 ms on mixed calls and 3.728 ms overall. The primary failed on all recordings. Local rebuild also met every interval. Dense rebuild missed seven times in 3,816 calls, changing three steps; this comparison changes the algorithm. Summed squared tracking error was 351,100 cell² per pass for incremental and local, versus 351,104, 351,505 and 351,505 for dense. No probe ended a tick blocked. All arms met 33.333333 ms. Extra work survived the change of map implementation; a delivery effect did not.

#pagebreak()
= Dispatch on a running host

V36 replaced retrospective thresholding with an actual periodic producer, FIFO worker process and software actuator on Windows. It asked whether work completed too late to affect the current motion would distinguish commit from rollback. A 2 cm grid and a limit of 1 m/s per axis imply one cell per 20 ms. We set the period and relative deadline to 20 ms before timing. This is a simulation design choice independent of measured runtimes, not an external device specification.

== Release, receipt and motion

At each nominal release the main process sends the current position and absolute deadline. The worker uses that position to clip a view of a 256 × 256 map of moving rectangles, static corners and walls. It computes squared clearance capped at 256 at a 7 × 7 neighbourhood. The probe minimizes squared distance to a target over neighbours with squared clearance at least four, including stay. Ties prefer clearance then index. It stays if none is eligible. The target changes halfway through the trial. Its next pose affects the next observation. A separate receiver timestamps the reply. At the nominal cutoff the actuator accepts only a reply timestamped by that deadline; otherwise it repeats the last velocity. We log actual wake time separately. The plant advances one simulation step even on late wake-up. This is neither continuous hardware actuation nor a hard real-time guarantee.

The worker either retains every completed map or rolls back if the worker finish timestamp exceeds the deadline. That timestamp precedes sending; a reply can be late in transit even if its map committed. Map tiles have 64 × 64 cores and 16-pixel halos. Additional controls rebuild all tiles or only the exact query crop. The worker includes observation generation, map work, choice and a field digest. We replayed positions, commands and cache writes and checked every queried value against explicit nearest occupied pixels. No synthetic background workload or shorter quota was introduced.

#data(([Method],[Median (ms)],[Range (ms)],[Worst call (ms)],[Late],[Lost steps]),
[Commit],[3.18],[3.02–5.20],[10.51],[0],[0],
[Rollback],[3.39],[3.10–6.08],[8.61],[0],[0],
[Local rebuild],[0.95],[0.82–1.00],[2.16],[0],[0],
[Dense rebuild],[3.50],[3.03–4.82],[8.73],[0],[0])
#caption[*Table 7. Nominal release to receiver timestamp.* Median and range of ten 80-tick trial medians per method. Five layouts each ran twice with randomized order. Worst call is across all 800 replies per method.]

All replies arrived before their deadline. The sampled actuator nevertheless woke up to 1.286 ms after the cutoff. We observed no worker rollback, so the paired lost-step criterion failed for lack of exposure. Commit and rollback each built 12,206 tiles versus 12,800 for dense. These data cannot rank the transaction rules under overload. Absolute releases, dispatch jitter and transport are observed here; the host scheduler's actual preemption events and physical actuator timing are not. Host utilization ranged from 9.3% to 40.7% across instrumented blocks. Other research processes were not isolated. The experiment supplies no measured bound on future latency.

#pagebreak()
= How far can local rebuilding suffice?

V48 kept the 20 ms period and deadline. Instead of reducing available time, we changed how much of the current field a consumer requests. For a speed limit of 1 m/s along each axis and a cell width of 2 cm, radii 40 and 80 span 0.8 and 1.6 seconds of possible travel from the current pose. Adding the distance cap of 16 cells to radius 80 reaches the full sensor radius of 96. These are explicit design demands. We have no field estimate of their frequency.

== Equal answers under three query contracts

Each worker returns a digest of the requested square clipped to the lattice. The plant uses the original central steering rule. Thus an extended consumer increases the work without making the extra queries necessary to steer. Local rebuilding transforms the requested square and its halo. For each queried cell any point omitted by that crop is beyond the cap. The tiled methods maintain the full map. On each call the worker assembles the square from the tile cores, including an extra full-field assembly in this implementation. We checked every digest against a separate global transform, replayed the cache tags and checked receipt times and actions.

#data(([Radius], [Local], [Commit], [Rollback], [Local − commit], [Worst receipt]),
[3],[0.97],[4.57],[3.80],[−3.59],[11.61],
[40],[1.36],[4.23],[4.14],[−2.82],[10.75],
[80],[2.21],[3.91],[4.12],[−1.81],[10.00])
#caption[*Nominal release to receipt in milliseconds.* First three columns after radius are medians of ten trial medians. The difference is the median of paired trial differences. Worst receipt is the maximum across the three methods and all calls at that radius. Five fresh layouts, two passes each, 80 ticks per trial. All nine arms ran in randomized order within each layout and pass.]

== The engineering claim that remains unproved

On this Windows host local rebuilding was faster than commit on all 30 trial pairs. The margin narrowed at the largest radius. All 7,200 replies arrived on time, so rollback never discarded a map and no late reply changed a command. The criterion requiring fewer late replies and fewer changed actions in both passes failed at every radius. V36 and V48 together expose no delivery benefit from retention. These are host observations, not a worst-case guarantee for other schedules or devices.

The design decision is conditional on the output contract. V42 admits a fresh local answer at minimum service, while complete-map delivery can require old inputs. V48 also favors the simple crop within the requested range. A full persistent field could serve other consumers, but their number, overlap, synchronization costs and acceptable age would have to be measured. The constructed rollback failure alone cannot justify that design.
