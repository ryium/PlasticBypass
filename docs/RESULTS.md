# PlasticBypass experiments

[Overview](../README.md) · [Paper (PDF)](../paper/PlasticBypass.pdf) · [日本語](RESULTS.ja.md) · [Protocol index](../reproducibility/ARTIFACT_APPENDIX.md#paper-phases) · [Reviewer questions](REVIEWER_RESPONSE_MATRIX.md) · [Limitations](LIMITATIONS_AND_CAVEATS.md)

We tested quantized Qwen3-235B-A22B-Instruct-2507 on one RTX 4070 Ti with 12 GB VRAM, 32 GB of host RAM and a WD_BLACK SN770 SSD. D1 denotes PlasticBypass with directional decay. The Oracle runs every selected expert on the same quantized model.

## Phase 1 · Throughput at equal memory

Each method had **181.78 MiB** of additional GPU memory. D1 used it to predict expert outputs in 32 consecutive layers. The static cache held 27 experts selected on separate calibration tasks and loaded before timing. The dynamic least-frequently-used (LFU) cache started empty. Timing included admissions and compaction. Oracle left its reservation unused.

We split the code tasks into three disjoint sets of 12 and timed each set twice. In each of the 6 blocks we ran all four methods in a fixed order and then in reverse order. Each run started with fresh state.

| D1 vs control | Decode throughput | 95% interval | Total decode time | Device MB/step | Adjusted p for throughput |
|---|---:|---:|---:|---:|---:|
| SSD Oracle | +8.21% | +7.58% to +8.84% | -9.54% | -9.33% | 0.046875 |
| Static expert placement | +4.05% | +3.45% to +4.66% | -5.92% | -5.92% | 0.046875 |
| Dynamic LFU | +4.25% | +3.66% to +4.84% | -6.10% | -6.02% | 0.046875 |

![Block-paired throughput gains and intervals for the three controls](../paper/figures/controls.svg)

We test the six block log ratios with one-sided exact sign flips, then apply Holm correction across controls per endpoint. The intervals use a two-sided t approximation on the log scale. These repetitions measure timing variability on a fixed schedule. Only the crossover supports the statistical claim against the caches.

## Phase 2 · First visits to public tasks

Each benchmark starts with empty fast weights. Questions share fast weights and have independent attention state. No problem repeats within a stream. Exposure during pretraining is unknown. These are **single runs** against the same quantized Oracle. Throughput counts timed decode steps and excludes prefill and grading.

| Task | Correct (Oracle → D1) | D1 tok/s | Throughput change | Total decode time | Device MB/step saved |
|---|---:|---:|---:|---:|---:|
| HumanEval+ with extra tests | 57/64 → 56/64 | 1.171 | +46.01% | -36.12% | 35.00% |
| GSM8K | 29/32 → 30/32 | 1.101 | +37.63% | -41.33% | 30.58% |

![First 100 steps, later steps and overall speed for HumanEval+ and GSM8K](../paper/figures/sessions.svg)

**Short sessions can cost more.** Relative to Oracle, D1 throughput changed by -1.69% on HumanEval+ and -1.57% on GSM8K over the first 100 steps. For the remaining steps, the gains were +46.64% and +39.16%, respectively. Total decode time also depends on the number of generated steps. These subsets do not establish accuracy equivalence.

## Phase 3 · Decay, accuracy and throughput

We varied how the gate reduces confidence after accepting a prediction. Mean forward KL measures the divergence from the Oracle’s next-token distribution on a shared prefix. Lower values indicate closer agreement.

With the same 32 target layers, no decay gave the highest throughput (1.0144 tok/s). Strong isotropic decay gave the lowest audited KL (0.00996 nats). Directional decay reached 0.9809 tok/s at 0.04178 nats.

![Audit KL versus throughput for four decay rules](../paper/figures/decay.svg)

## Phase 4 · How many layers can use predictions?

D1 passed the registered expansion criteria at **40 consecutive layers**. At 48 it passed 36/36 short code tasks, yet mean audited code KL was 0.06253, above 0.050. Intermediate depths remain untested.

![Paired KL and code counts over three substitution depths](../paper/figures/depth.svg)

The zero-output control uses the positions where D1 accepted a prediction. Replay follows D1’s generated tokens for the KL comparison. Free generates its own tokens for the pass counts. Both use a saved mask, so neither measures the speed of a standalone gate.

The conditional 40-layer HumanEval+ comparison reused the first 32 problems from Phase 2. D1 passed 28/32 and zero substitution passed 27/32. Only D1 reached the registered floor, but the paired difference was inconclusive (two-sided exact McNemar p = 1.0).

## Phase 5 · Retrospective comparison across models

![Three historical configurations with local error, residual-stream error and tail drift](../paper/figures/geometry.svg)

The tail ratio compares mean hidden-state drift at the final model layer with drift at the last targeted layer. A ratio below one indicates contraction.

Out of 78 code tasks, passes changed from 59 to 60 on 30B, 76 to 68 on 120B and 78 to 78 on 235B. Architecture, storage, precision and routing changed together. See the [method and cross-model comparison](../paper/PlasticBypass.pdf) before generalizing.
