# Artifact appendix

## Claim boundary

This is an **offline result-reproduction artifact**. A CPU can recalculate the tables, paired tests, matched-mask checks and vector figures using the four evidence ZIPs. It cannot launch the research engine, rescore answers, verify every original checkpoint or benchmark other hardware. No upstream code, model weights, KV tensors, raw programs, prompt text, answers or token IDs are required. Treat the task outcomes as observations. Do not execute generated code to check these results.

The recorded protocols were fixed locally before the relevant runs. [Protocol index](protocols/index.json) records both the original and distribution digests. Parent references inside a protocol refer to **original** digests. Exports substitute logical roots for paths and device indices. Prompt strings are replaced by SHA-256 of their exact UTF-8 bytes. Additional task payloads use hashes of sorted compact JSON followed by LF. A field called `tokens` in the public protocol is a count. Framing, benchmark IDs, order, timing conventions, exclusions, failed criteria and revisions remain visible. These exports are not byte-identical preregistrations or evidence of a third-party timestamp.

## Paper phases

The [mechanism diagram](../paper/figures/mechanism.svg) precedes the numbered results. Each of the five numbered figures corresponds to one phase in the [results guide](../docs/RESULTS.md). Historical IDs in the protocol projections, archive members and reducer keys are preserved so that old checksums and analysis scripts remain usable.

| Paper phase | Question | Source IDs and protocol | Archive and result keys |
|---|---|---|---|
| Phase 1 | Throughput at equal memory | [P0, P1, P1b](protocols/protocol_11.json) | `pb-controls-v1.zip` · `common`, `p1`, `test` |
| Phase 2 | First visits to public tasks | [P2a, P2b](protocols/protocol_11_p2_amendment.json) | `pb-unseen-v1.zip` · `HE`, `GS` |
| Phase 3 | Decay at 32 layers | [P3a](protocols/protocol_11_p3_amendment.json) | `pb-scaling-v1.zip` and Phase 1 baseline · `trace`, `p3` |
| Phase 4 | Scaling and matched masks | [P3b](protocols/protocol_11_p3_amendment.json) | `pb-scaling-v1.zip` and Phase 1 baseline · `decision`, `p3`, `tiebreak` |
| Phase 5 | Retrospective comparison | 8B-2 and 8C, [9C](protocols/protocol_9c.json), [10 Gate 2](protocols/protocol_10_gate2.json) | `pb-context-v1.zip` · `context` |

Phase 5 reuses earlier measurements. It adds no new trials. The 30B audit and timing came from separate stages. The direct comparison of cache policies is confined to Phase 1.

## Minimal workflow

From the repository root, run the unit tests with Python 3.10 or newer. The tests use the standard library and local fixtures. They require no evidence archives.

```sh
python -I -B -m unittest discover -s reproducibility/tests
```

To reconstruct the reported numbers, you also need about 500 MiB of free host memory and [four separate evidence archives](#four-release-assets). They are excluded from Git. [RELEASE_SHA256SUMS.txt](RELEASE_SHA256SUMS.txt) lists their names and checksums. The commands below expect the original ZIPs in a sibling directory named `release_staging`. You can substitute the path to another directory. The verifier reads each archive in place and makes no network requests.

```sh
python -I -B reproducibility/verify_paper_numbers.py ../release_staging
python -I -B reproducibility/scripts/recount.py ../release_staging > results.json
python -I -B reproducibility/scripts/figures.py ../release_staging
```

The verifier checks [the release list](RELEASE_SHA256SUMS.txt), the member manifests, protocol ancestry, session order, memory and I/O accounting, equality digests, audit positions, statistics, manuscript and README numbers and the regenerated figure bytes. It exits nonzero on disagreement. The generator checks without writing by default. Add `--write` only to regenerate the SVGs and PDFs. For the publication preflight see [the checklist](../docs/RELEASE_CHECKLIST.md).

The numerical map stores the ordered numerical tokens in each checked document. Array entries pair a result key and a Python format specification. Literal entries freeze identifiers, model names, counts in the experimental design, mathematical constants, section numbers and other fixed text. The generated citation block is checked through the metadata source. The map does not infer meaning from prose. The [origin comparison](origin_check.json) records a separate check made where the original private summaries were available. Its input hashes provide provenance, not independent access to those private files.

## Four release assets

| File | Observation units and source | Main output keys |
|---|---|---|
| `pb-context-v1.zip` | Historical timing records for 30B, 120B and 235B, quality flags, local error pairs, per-turn weighted means or layer curves. 30B uses the 16-layer reference geometry and K=32 speed arm. | `context` |
| `pb-controls-v1.zip` | Calibration counts, observer timings, the Phase 1 common stream, D1 and Replay audits, 576 crossover turns, and the affected block's first and repeat timings. | `common`, `p1`, `test`, `checks` |
| `pb-unseen-v1.zip` | Public trials with step clocks, frozen grade flags, eight audited questions per dataset, matched code Replay, and recovery measurements. | `HE`, `GS`, `p2` |
| `pb-scaling-v1.zip` | Ablations, 40/48-layer tests, 24-task timing, 32-item coding follow-up, differential audits, matched update moments, observer and repeated I/O checks. | `p3`, `trace`, `tiebreak`, `timing`, `decision`, `monitor` |

Each ZIP contains only UTF-8 JSON and JSON Lines. Filenames are relative, entries carry fixed archive timestamps, and private source references are basenames and hashes. The manifests cover member bytes except the manifest itself. The outer digest covers the manifest. An independently trusted copy of the release list is needed to detect replacement of the entire distribution. File hashes are not signatures.

### Data dictionary

- `normal.jsonl` and `blocks.jsonl` contain one record per completed trial. IDs are stream-local. The zero-based task locator is `j`. The field `source` is the hash of the canonicalized private row. `signature` binds saved output, routing, stop and KV evidence without releasing the arrays. Durations are integer nanoseconds. `times` contains cumulative nanoseconds within a question. `offset` counts earlier decode steps in the stream. `requested` is the completed unbuffered payload in bytes. `disk_B` is a whole-device read-counter delta that can also include other reads.
- In Phase 1, A means Oracle, S static, L LFU, D D1, Z independent Zero-Drop and F Free. In Phase 2, HE and GS denote the two public streams. In Phase 3, N means no decay, I stronger isotropic and W weaker isotropic. In Phase 4, D40 and D48 denote expanded D1 arms. F40 and F48 denote Free. H40 and Z40 are the conditional HumanEval+ pair and T40 is the separate 24-task timing. Phases 3 and 4 reuse baseline rows from Phase 1. R in an audit denotes Replay. The W arm label is independent of the matrix symbol.
- `mask` concatenates binary decisions in time-major, increasing-layer order. `hits` counts accepted positions in normal records. In `audit.jsonl` it is a list of rows ordered as step, layer, teacher norm, applied norm, error norm, relative residual, cosine, stream ratio and score. Null cosine denotes a zero vector. `kl` and `match` include the first prediction. `drift` contains one 94-layer vector per timed step. `prefix_sha` commits to the shared prefix. Replay uses its own KV evolution.
- `trace.jsonl` contains scalar sufficient statistics for one-step trace changes. For each matched hit, use 0.01 times `v2 / den` for directional decay and the isotropic rate times `672 - pre` for uniform decay. The stored values omit feature vectors. `monitor.jsonl` contains sampled bytes, page counts and process counters. `trials.jsonl` lists requested and observed read bytes per direct-I/O probe.
- Context tables retain CSV string types for flags and some numbers. The 30B local pairs use the end of layer 31 for the stream drift denominator. The 120B tail starts at 27. The 235B historical audit weights local means by the number of accepted positions at each turn. The respective timing estimates use the original geometric mean of paired within-block rates for 30B and pooled within-arm rates per block for both SSD systems.

### Statistics and interpretation

For each block, pool steps and seconds over both executions per arm. Divide total seconds and GB by two when reporting a single-run level. Their ratios cancel that factor. Take the log of D1 divided by each control, average over six blocks and exponentiate. Confidence limits use the sample standard deviation and the two-sided t critical value for five degrees of freedom. Enumerate all 64 sign flips including ties. Lower time and fewer bytes are favorable. Apply Holm adjustment to the three controls within each of six endpoints. Only throughput is primary. Endpoint fields `mb` and `gb` use device counters. The `req_` fields use payloads.

Average KL across prediction positions, error across actual hits and layer drift across decoded positions. Compute both tail ratios after pooling. Empty hit sets and zero drift denominators give nulls. A paired exact McNemar test conditions on discordances. Single streams are descriptive. Process monitoring overhead compares the mean observed duration with the mean unsampled duration. First-attempt metrics in the incident members do not add tasks to any denominator.

## Obtaining inputs for a separate hardware replication

These steps document the tested configuration. They are not prerequisites for offline analysis. Fetch only the needed artifacts from the cited upstream release at the specified commit, under the publisher's terms. Verify SHA-256 before packing. Keep inputs outside the repository. The instructions describe the original transformations, not an executable inference package.

| Input | Pinned upstream revision | Mapping |
|---|---|---|
| [Qwen3-Coder-30B-A3B-Instruct](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/tree/b2cff646eb4bb1d68355c01b18ae02e7cf42d120) | `b2cff646eb4bb1d68355c01b18ae02e7cf42d120` | Use the safetensors index and local mixed packing described below. |
| [gpt-oss-120b](https://huggingface.co/openai/gpt-oss-120b/tree/b5c939de8f754692c1647ca79fbf85e8c1e70f8a) | `b5c939de8f754692c1647ca79fbf85e8c1e70f8a` | Native MXFP4 blocks, scales and biases. [120B protocol](protocols/protocol_9c.json). |
| [Qwen3-235B-A22B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507/tree/ac9c66cc9b46af7306746a9250f23d47083d689e) | `ac9c66cc9b46af7306746a9250f23d47083d689e` | Upstream configuration, tokenizer and non-thinking template. |
| [Unsloth GGUF conversion](https://huggingface.co/unsloth/Qwen3-235B-A22B-Instruct-2507-GGUF/tree/437d6915c5c512869e4cf8b16b840bbe3fb172bc/UD-Q2_K_XL) | `437d6915c5c512869e4cf8b16b840bbe3fb172bc` | Use both UD-Q2_K_XL shards. Sizes and SHA-256 are in [the acquisition protocol](protocols/protocol_10.json). |

**30B.** Keep router and norm tensors in BF16. Pack embeddings, head and attention maps as INT8 per output row with a half-precision maximum-absolute-value scale divided by 127. On layers 1, 2, 3 and 46, use groups of 64 with scales from the maximum absolute value divided by 7. Round, clamp to −8 through 7, offset by 8, then pack the even code in the low nibble. For the other layers, use a half-precision RMS scale for each group of 128. Quantize by flooring the scaled value plus two, saturate to 0 through 3, and pack four codes per byte starting at the low bits. This earlier series used a different memory path.

**120B.** Read the safetensors index. For each expert, emit the gate/up blocks, scales and biases followed by the down blocks, scales and biases in storage order. The six component lengths are 8,294,400, 518,400, 11,520, 4,147,200, 259,200 and 5,760 bytes. Pad each SSD record from 13,236,480 to 13,238,272 B. Layers 5 through 30 are SSD-resident. The original SSD path was synchronous.

**235B.** Read both version-3 GGUF headers, account for 32-byte tensor alignment and index tensors by name. For each of 94 layers, split the three expert tensors into 128 equal contiguous slices along the expert axis. Emit gate, up, down for expert 0, then expert 1 and so on. Preserve the original block bytes. Gate and up matrices use Q2_K with 84 B per 256 parameters. Down uses Q3_K or Q4_K with 110 or 144 B per 256. Each aligned expert record is 6,832,128 or 7,667,712 bytes. Concatenate non-expert tensors in header traversal order. Compare [the packed digests](packing_manifest.json) for every layer and the dense region. No trained values are in that manifest.

The original primary machine used Windows, a 12 GB RTX 4070 Ti, 32 GB system RAM and a WD_BLACK SN770 NVMe SSD. Fix layers 0–7 and 86–93 to 26 GPU and 102 pinned experts per layer. Use 4,096-byte aligned pinned slots, `FILE_FLAG_NO_BUFFERING | FILE_FLAG_OVERLAPPED` and only the current layer's routed eight requests. Verify `IOCTL_DISK_PERFORMANCE` increments separately. Device bytes can include unrelated I/O. Hardware and paths are not prerequisites for the reducer.

For the signed sketches, draw bucket indices then binary signs using a CPU PyTorch generator seeded with 20261223 plus the input dimension plus 208. Accumulate signed values in index order, circularly convolve with a real FFT, and normalize. The [paper](../paper/main.tex) defines feature weights and updates. Initial attention state is question-specific. Reset the fast state only at the defined stream boundaries.

## Public benchmark reconstruction

Use the [Phase 2 amendment](protocols/protocol_11_p2_amendment.json) for asset URLs, SHA-256, selected IDs, answer extraction, stop and scoring rules. Use HumanEval+ v0.1.10 at `68cd26d53a0dec69f85eafe1f82a2a74155a2bd6`, EvalPlus v0.3.1, and GSM8K main/test at `e53f048856ff4f594e959d75785d2c2d37b678ee`. Sort the official HumanEval task IDs or unsigned decimal GSM test indices by the hexadecimal SHA-256 of UTF-8 `110235:` followed by the ID, breaking ties on ID. Use the first 64 and 32 respectively. No replacement or revisits.

For HumanEval+ concatenate the following single line, two LF characters and the exact upstream prompt.

```text
Complete the Python function specified below. Return the complete Python solution including any necessary imports and the original function signature. Output only Python code, without tests or explanation.
```

For GSM8K use the following line, two LF characters and the exact question.

```text
Solve the following math problem. Show your reasoning briefly. End your answer on a separate line with #### followed by the final numerical answer.
```

Wrap as a single user message with the official generation prompt. Match the UTF-8 prompt hashes before wrapping. The original evaluator used a sandbox with private mount, process and network namespaces. The released analysis never executes candidate answers. The internal repair and prose questions are represented by IDs and hashes, so their outcomes can be recounted but those prompts cannot be reconstructed from this package.
