# Limits of the evidence

## Timing and memory

- One machine, one quantization of the primary model, one storage layout, greedy batch-one decode. The reported rates exclude initialization, prompt processing, KV restoration, score computation, instrumentation-only audits and downtime. Token counts can differ. Measure time and steps separately.
- The 32-layer memory-matched crossover has 6 timing blocks and three distinct 12-question schedules. The adjusted positive-gain p value 0.046875 is close to 0.05. The one-sided test requires sign symmetry. t intervals are unadjusted, approximate, and do not guarantee a minimum effect. Public streams, ablations and expanded depths have no repeated timing inference.
- The 181.78 MiB number is the fixed extra reservation per comparison arm. It excludes ordinary model and runtime allocations. The 40- and 48-layer runs reserved 227.23 and 272.67 MiB. Each has a matched Free arm. The common Oracle reference for those descriptive rates is the 32-layer reservation.
- Unbuffered reads bypass the Windows file cache. Device counters still include other processes and SSD firmware remains outside our observation. No inference about physical NAND transactions or writes to specific files follows from these counters.
- Across Phases 3 and 4 the process counters observed 5783 hard faults and the system reported 30551 page outputs. Sampled end checks cannot establish continuous page residency. Process write bytes during monitored intervals were 0 while device-wide writes were 163966976 B. ETW was unavailable.
- The Phase 1 crossover and Phase 2 public streams each had a failed end-of-turn residency check. Valid payload pages fell to 1559941 and 2147664 respectively out of 2862000. Their archived replacements retained the trajectory. The files named `incidents.jsonl` preserve first and repeat timings. The Phase 2 recovery rule followed the Phase 1 crossover precedent and was supplemental. Preflight attempts that did not generate an answer are outside the released trial denominator.

## What accuracy can establish

The Oracle runs the original expert computation at the tested compression. It says nothing about quality lost before the experiment through compression. The 120B system lost eight code passes, despite a higher rate. Neither contraction nor a low relative stream error guarantees functional success. The three systems differ in model family, packing, hardware path, task lengths and routing.

Phases 1 and 2 did not meet the combined pass-gap and KL targets against zero output. The 48-layer run concentrated 96.91% of code KL in one passing item. That item remains in the primary result. At 40 layers, the follow-up reused the first 32 public tasks and crossed the floor by a single paired difference. Its two-sided exact McNemar test was inconclusive. This comparison was selected by a threshold rule and shares examples with Phase 2. The experiment leaves open how an autonomous gate without an output predictor would perform.

Only a matched teacher-forced prefix supports the replay divergence comparison. Free generation may visit different hidden states at the same step. Beyond the D1 mask, Free runs the Oracle. The cost of making the mask is excluded. Replay KL cannot describe Free's entire path.

The internal code tasks have a ceiling effect. The public questions occur once within the session. Neither embedding similarity nor pretraining contamination is ruled out. The public streams are deterministic subsets, not entire-benchmark estimates. No individual task was removed for running long.

## What the artifact verifies

The verification scripts recompute statistics from recorded observations and grading decisions. Model kernels, credentials, environment logs, solutions, token sequences, feature vectors and dataset text are absent. A matching digest establishes consistency with the distributed bytes. It cannot prove who recorded a measurement, that local protocols were publicly timestamped before inference, or that the original grader was correct. Any publication timestamp dates the release of these materials. It cannot retroactively establish the registration date.
