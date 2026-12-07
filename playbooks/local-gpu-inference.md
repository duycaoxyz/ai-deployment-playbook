# Local GPU Inference Playbook

Rules and measured tuning wins for running sovereign, on-premise LLM and media inference on owned AMD, Tenstorrent, and Apple Silicon hardware.

## Core operational rules

1. **VRAM-only policy.** Never split layers onto system RAM/CPU for production interactive workloads. Pick a quant and context budget that fits cleanly inside card VRAM.
2. **Strict single-card / no-splitting policy.** Do not split a single model across eGPU links. Run independent single-card replicas with role separation: Card A for interactive chat + vision, Card B for background coding and parallel subagent pools.
3. **One primary owner per GPU.** Prevent silent VRAM contention between LLM servers and image/video pipelines with explicit card guards (`gpu-card-guard`) and job queues.
4. **Measure on metal, never trust memory.** Quantization, KV cache cost, and speculative decoding vary sharply across engines (`llama.cpp`, `hipfire`, `Nib`) and architectures (dense vs MoE vs hybrid Mamba). Benchmark every swap at both short and deep (65K to 115K) context.

## Measured bare-metal wins

| Bottleneck | Before | After | Fix |
|---|---:|---:|---|
| Model weight read speed | 107 MB/s (NAS) | 944 MB/s (USB4 SSD) | Stage hot weights and venvs on local NVMe/USB4 SSD (8.8x faster) |
| ComfyUI cold startup | 13+ min | ~2 min | Mount Python venv images off hot SSD instead of network storage (6.5x faster) |
| ROCm dual-process idle draw | 106 W (100% busy) | 9 W (0% busy) | Set `GPU_MAX_HW_QUEUES=1` on secondary ROCm services sharing a card (-91% idle draw) |
| Radeon AI PRO R9700 thermals | 92 C at 300 W | 86 C at 250 W | Firmware power cap; decode stayed flat at 87.4 tok/s (memory-bandwidth bound) |
| Deep-context MoE decode (115K) | 48-51 tok/s (DFlash2) | 80 tok/s (plain `rdna-boosts`) | Drop draft model at deep context; frees 1-2 GiB VRAM and improves prose |

## Live dual-card layout (2x RX 7900 XTX, ROCm 7.2.4 `gfx1100`)

Both cards run independent single-card replicas of `Qwen4-35B-A3B-Heretic-IQ4_XS.gguf` (35B total / 3B active MoE) on `stew675/llama.cpp` `rdna-boosts` (`97fade1`):

- **Card A (OCuLink, `:8080`):** 320K unified context (`-c 327680`), 2 slots, `q4_0` KV + vision (`mmproj`). **132 tok/s** short, **108 tok/s** at 65K, **80 tok/s** at 115K, **165.5 tok/s** 2-slot aggregate (interactive chat + orchestrator + vision).
- **Card B (USB4, `:8082` + `llm-pool :8085`):** 256K unified context (`-c 262144`), 3 slots, `q8_0` KV, `-ub 1024`, no vision. **98-100 tok/s** short, **87 tok/s** at 65K, **80.5 tok/s** at 115K, **2,618-2,718 tok/s** prefill (dedicated 3-slot `opencode` coding + `delegate_task` worker pool with zero interactive contention).

## Engine diversity and hardware roadmap

- **Single-card MoE benchmarks (3B active):** `Qwen3.6-35B-A3B` reached 259 tok/s on `hipfire` (`mq4r`) and 155 chat / 535 edit tok/s on `llama.cpp` (`rdna-boosts` + MTP 3 + n-gram). `Inkling 2 Mini` on `Nib` v0.5.0 with DSpark MTP and sparse pages reached 178 to 222 tok/s single-stream (271.5 tok/s aggregate across 2 slots).
- **Dense coding models (27B):** `hipfire` v0.4.5 with own MTP head tripled prefill speed over `llama.cpp` (2,243 vs 754 tok/s at 21k prompt) and lifted deep-context decode at 100k tokens from 29 to 77 tok/s.
- **Hybrid Mamba-2 MoE (1M context):** Tiny KV cache footprint (~4 to 5 MiB per 1k tokens) enables 4 x 262k slots on a single 24 to 32 GB card (`Nemotron 3.5 Lightning 30B-A3B`: 190 chat / 720 edit tok/s).
- **Next-stage sovereign hardware roadmap:** **4x Tenstorrent Blackhole p150a (128 GB)** for disaggregated prefill and non-Nvidia/AMD open-silicon exploration, plus an ordered **Mac Studio M5 Ultra 256 GB** (arriving Feb 2027, 192 GB usable memory cap for large local MLX builds).
