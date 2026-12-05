# Local GPU Inference Playbook

Rules and measured tuning wins for running sovereign, on-premise LLM and media inference on owned AMD and Tenstorrent hardware.

## Core operational rules

1. **VRAM-only policy.** Never split layers onto system RAM/CPU for production interactive workloads. Pick a quant and context budget that fits cleanly inside card VRAM.
2. **One primary owner per GPU.** Prevent silent VRAM contention between LLM servers and image/video pipelines with explicit card guards and job queues.
3. **Measure on metal, never trust memory.** Quantization, KV cache cost, and speculative decoding vary sharply across engines (`llama.cpp`, `hipfire`, `Nib`) and architectures (dense vs MoE vs hybrid Mamba). Benchmark every swap with repeatable prompt suites.

## Measured bare-metal wins

| Bottleneck | Before | After | Fix |
|---|---:|---:|---|
| Model weight read speed | 107 MB/s (NAS) | 944 MB/s (USB4 SSD) | Stage hot weights and venvs on local NVMe/USB4 SSD (8.8x faster) |
| ComfyUI cold startup | 13+ min | ~2 min | Mount Python venv images off hot SSD instead of network storage (6.5x faster) |
| ROCm dual-process idle draw | 106 W (100% busy) | 9 W (0% busy) | Set `GPU_MAX_HW_QUEUES=1` on secondary ROCm services sharing a card (-91% idle draw) |
| Radeon AI PRO R9700 thermals | 92 C at 300 W | 86 C at 250 W | Firmware power cap; decode stayed flat at 87.4 tok/s (memory-bandwidth bound) |

## Speculative decoding and engine selection

- **MoE models (3B active):** Highest single-card and dual-card throughput. **Qwen4-35B-A3B abliterated** (55.5B multimodal IQ4_XS) runs live across dual RX 7900 XTXs (48 GB VRAM). On a single card, `Qwen3.6-35B-A3B` reached 259 tok/s on `hipfire` (`mq4r`) and 155 chat / 535 edit tok/s on `llama.cpp` (`rdna-boosts` + MTP 3 + n-gram). `Inkling 2 Mini` abliterated on `Nib` v0.5.0 with DSpark MTP and sparse pages reached 178 to 222 tok/s single-stream (271.5 tok/s aggregate across 2 concurrent slots).
- **Dense coding models (27B):** Strongest single-card reasoning quality, but prefill-heavy. `hipfire` v0.4.5 with own MTP head tripled prefill speed over `llama.cpp` (2,243 vs 754 tok/s at 21k prompt) and lifted deep-context decode at 100k tokens from 29 to 77 tok/s.
- **Hybrid Mamba-2 MoE (1M context):** Tiny KV cache footprint (~4 to 5 MiB per 1k tokens) enables 4 x 262k slots on a single 24 to 32 GB card (`Nemotron 3.5 Lightning 30B-A3B`: 190 chat / 720 edit tok/s).
- **Disaggregated prefill/decode roadmap:** Pairing compute-dense prefill silicon (e.g., 2x Tenstorrent Blackhole p150a targeting ~4,600 to 5,000 tok/s prefill) with bandwidth-dense decode GPUs (RX 7900 XTX at 85 to 272 tok/s) removes the 40 to 110 s agentic TTFT wall.
