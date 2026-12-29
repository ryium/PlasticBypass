# PlasticBypass

[**Paper (PDF)**](paper/PlasticBypass.pdf) · [LaTeX](paper/main.tex) · [Results and figures](docs/RESULTS.md) · [Reproduction guide](reproducibility/ARTIFACT_APPENDIX.md) · [日本語](README.ja.md)

**PlasticBypass reduces SSD reads during mixture-of-experts (MoE) decoding by predicting the combined output of the selected experts.**

In our Qwen3-235B setup, 78 of the model’s 94 layers store their expert weights on an SSD. The router selects eight experts per layer for each token. Reading all the selected weights from those layers transfers about 4.32 GB per decode step.

PlasticBypass targets 32 consecutive layers. At each one, a small predictor on the GPU estimates the **weighted sum of all eight expert outputs**. When the layer accepts the prediction, it skips all eight reads and expert computations for that step.

![The upper path uses the prediction and skips SSD reads. The lower path runs the eight selected experts and uses their combined output to update the predictor.](paper/figures/mechanism.svg)

## How it works

Each target layer keeps two matrices called *fast weights*. Given the hidden state, selected expert IDs and routing weights, `W` predicts the combined output. The gate uses `P` to compute a score `s` that reflects how well previous observations cover the current input.

- **At `s ≥ 0.70`, use the prediction.** Directional decay (D1) updates only `P`, lowering the score along the current input direction to encourage a later recheck.
- **At `s < 0.70`, run the selected experts.** The layer uses their actual combined output, corrects `W` using the prediction error and updates `P` from the input.

The fast weights start fresh each session and adapt only during decoding. Model weights stay frozen. Attention runs at every layer.

## Results on Qwen3-235B

We tested Qwen3-235B-A22B-Instruct-2507 (`UD-Q2_K_XL`) on one RTX 4070 Ti (12 GB), with 32 GB of system RAM and an NVMe SSD. The fast weights for all 32 target layers use **181.78 MiB** of additional GPU memory.

**With the same GPU memory budget**, PlasticBypass increased code generation throughput by **4.05% over a static cache** holding 27 experts and **4.25% over a dynamic least-frequently-used (LFU) cache** across six paired timing blocks.

**On public benchmarks**, we compared PlasticBypass (D1) with **Oracle**, which runs every selected expert on the same quantized model. Each method processed each question once, with a fresh attention context. D1 kept `W` and `P` across questions within each benchmark.

| Benchmark | Correct<br>Oracle → D1 | Decode tok/s<br>Oracle → D1 | Speed gain | SSD bytes saved/step |
|---|---:|---:|---:|---:|
| HumanEval+ | 57/64 → 56/64 | 0.802 → 1.171 | +46.01% | 35.00% |
| GSM8K | 29/32 → 30/32 | 0.800 → 1.101 | +37.63% | 30.58% |

**D1 was slower than Oracle over the first 100 decode steps** on both benchmarks. The table covers each full stream and excludes prompt processing. [Warm-up curves](docs/RESULTS.md#phase-2--first-visits-to-public-tasks) · [Limitations](docs/LIMITATIONS_AND_CAVEATS.md)

## Reproduce the results

This repository contains the preprint and offline analysis tools. It excludes the inference engine and model weights. Run the unit tests with Python 3.10+ and no additional data.

```sh
python -I -B -m unittest discover -s reproducibility/tests
```

Recomputing the reported results and figures requires four separate evidence archives. Check the [filenames and SHA-256 digests](reproducibility/RELEASE_SHA256SUMS.txt) and place the ZIPs in `../release_staging/` without extracting them.

```sh
python -I -B reproducibility/verify_paper_numbers.py ../release_staging
```

## Cite this preprint

```bibtex
@misc{plasticbypass2026,
  title = {{PlasticBypass for SSD-Offloaded Mixture-of-Experts Decoding}},
  author = {{ryium}},
  year = {2026},
  howpublished = {Research preprint},
  note = {Artifact 1.0.0-rc.1},
  url = {https://github.com/ryium/PlasticBypass/blob/main/paper/PlasticBypass.pdf}
}
```

[Paper and figures (CC BY 4.0)](LICENSE-PAPER) · [Code (Apache-2.0)](LICENSE-CODE) · [Third-party notices](NOTICE)
