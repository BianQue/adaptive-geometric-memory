# Physical transfer study: not executed

**Decision.** Retain adaptive sensing only if it lowers actual acquisition cost under a predeclared bound on contact risk and a minimum completion rate. A depth pixel count cannot establish that a physical camera saves time, energy, exposure or motion.

## First check the sensor, before moving a robot

Compare a full read, sensor-level region-of-interest mode, and host cropping of the same frame on a metrology target. Interleave capture order. Record exposure, instrument and host timestamps, optical footprint, bandwidth, frame readiness, repositioning time, CPU/GPU work and power at the instrument if available. Estimate spatial coverage, depth bias, tail error and missingness against an independent scan. If region mode has the same acquisition cost, evaluate memory transfer separately and withdraw claims about sensor savings. Treat a crop as a full acquisition. Measure actual spacing as a function of distance and angle rather than treating commanded pitch as ground truth.

## Paired study

Use a controlled test cell and independently monitored, compliant surrogate tool. First obtain registered object geometry and reference clearances with motion disabled. Start with offline prediction. Any physical execution needs the lab’s existing limits, interlocks and oversight. Do not use this prototype as a motion controller. No physical test is authorized by this document.

- Unit: independently prepared layout and complete batch of requested tasks. Randomize policy order within layout. Reset and verify object poses between trials. Record failed resets. Split by site, object family and calibration session before fitting. Do not train and test on views of the same setup.
- Conditions: repeated, dispersed and mixed goals; surfaces narrower and wider than the measured pitch; transparencies, specularity, partial occlusions, drift and object motion. Distinguish motion of the camera from motion of objects. Include an online condition where future task coordinates are not available.
- Paired policies: uniform frame, one local high-resolution window, selective sampling with no reuse, full cache with early rejection, retained summaries, a measured-cost threshold router and a learned active-view comparator. Give them the same allowed views and task information. Count calibration, registration, prescan, all acquisitions, movement, cache writes and failed attempts.
- Outcomes: contact and successful task completion per request, contact conditional on execution, abstention, latency distribution, total acquired bytes, joules and peak resident bytes. Check for a policy that wins by refusing difficult tasks. Independent adjudication should use the synchronized traces, blind to the policy.
- In a separate pilot, measure paired variability and contact base rates. Specify non-inferiority margins and the contact-risk limit with the lab before looking at final outcomes. Choose the number of independent layouts via simulated power with layout random effects and adjustment for co-primary outcomes. Do not treat repeated measurements as independent. Pre-register the missing-trace rule, decision loss, protocol, exclusions and stopping rule before collecting the held-out set.

## Minimum record

```text
site_id, layout_id, reset_id, session_id, policy, randomized_order,
object_family, reference_mesh_hash, true_min_clearance_mm,
goal_batch_id, goal_id, candidate_id, task_reveal_time_ns,
intrinsics_id, extrinsics_id, robot_pose_at_capture, sensor_roi, sensor_mode,
nominal_pitch_mm, measured_pitch_mm, depth_path, valid_mask_path,
capture_start_ns, capture_end_ns, motion_start_ns, motion_end_ns,
index_version, index_bytes, fine_bytes, working_set_bytes, energy_j,
decision, abstention_reason, executed, contact_trace_path,
independent_contact_label, task_success, adjudication, exclusion_reason
```

The local records contain no physical contact traces synchronized to controllable regional acquisition. The simulated state is available to the evaluator but intentionally not to the policy. An offline replay that uses that hidden state to fill a real log would not address the missing evidence.
