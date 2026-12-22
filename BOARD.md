# Exploratory follow-up after contact results

For each of 64 new static thin layouts per workload, attempt eight decisions,
five candidate descents per decision, with either clustered or independent
goals. Compare the same additional cap of 65,536 range samples per board
after one shared 128 x 128 scan. An eager baseline uses the cap to sample
the entire board at 2 mm. Lazy methods sense 16 x 16 patches at 0.5 mm
and stop if the next observation would exceed the budget. Retain no fine
memory across candidates, retain only a 64-bit summary per sampled tile, or
retain full samples. Include a full-resolution, unrestricted reference.
Measure successful descents, contacts, abstentions, fine samples and
peak retained payload. The cap is deliberately tight. Calls to the ideal
sensor are not camera latency. Cache comparisons are under a common action
order, not comparisons against learned acquisition or a deployable sensor.
