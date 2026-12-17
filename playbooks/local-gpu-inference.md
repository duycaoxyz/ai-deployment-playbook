# Local GPU Inference Playbook

Rules and measured tuning wins for running sovereign, on-premise LLM and media inference on owned AMD, Tenstorrent, and Apple Silicon hardware.

## Core operational rules

1. **VRAM-only policy.** Never split layers onto system RAM/CPU for production interactive workloads. Pick a quant and context budget that fits cleanly inside card VRAM.
2. **Strict single-card / no-splitting policy.** Do not split a single model across eGPU links. Run independent single-card replicas with role separation: Card A for interactive chat and vision, Card B for background coding and parallel subagent pools.
3. **One primary owner per GPU.** Prevent silent VRAM contention between LLM servers and image/video pipelines with explicit card guards (`gpu-card-guard`) and job queues.
4. **Measure on metal, never trust memory.** Quantization, KV cache cost, and speculative decoding vary sharply across engines (`llama.cpp`, `Strata-rdna3`, `hipfire`, `Nib`) and architectures (dense vs MoE vs hybrid Mamba). Benchmark every swap at both short and deep (65K to 115K) context.

## Measured bare-metal wins

| Bottleneck | Before | After | Fix |
|---|---:|---:|---|
| Model weight read speed | 107 MB/s (NAS) | 944 MB/s (USB4 SSD) | Stage hot weights and venvs on local NVMe/USB4 SSD (8.8x faster) |
| ComfyUI cold startup | 13+ min | ~2 min | Mount Python venv images off hot SSD instead of network storage (6.5x faster) |
| ROCm dual-process idle draw | 106 W (100% busy) | 9 W (0% busy) | Set `GPU_MAX_HW_QUEUES=1` on secondary ROCm services sharing a card (-91% idle draw) |
| Radeon AI PRO R9700 thermals | 92 C at 300 W | 86 C at 250 W | Firmware power cap; decode stayed flat at 87.4 tok/s (memory-bandwidth bound) |
| Coding MoE decode & 115K prefill | 98-100 tok/s (`rdna-boosts`) | 232-244 tok/s (`Strata-rdna3` + DFlash2) | Zero-doorbell `q4_lite` + Heretic-distilled DFlash2 (74% accept), 144.6 tok/s @ 115K, 5,342 tok/s prefill |

## Live dual-card layout (2x RX 7900 XTX, ROCm 7.2.4 `gfx1100`)

Both cards run independent single-card replicas of `Qwen4-35B-A3B-Heretic` with `V2-DenseOnly:1.5` baked at `Q8_0` (0% refusal, zero runtime LoRA overhead):

- **Card A (OCuLink, `:8080`):** `stew675/llama.cpp` `rdna-boosts` (`97fade1`), `SMX4_L-V2`, 256K unified context, 2 slots, `q8_0` KV cache + Q8_0 vision projector. Measured live: **111-121 tok/s** short and **88.4 tok/s** at 65K (interactive Hermes chat, vision, and guarded overflow).
- **Card B (USB4, `:8082` + `llm-pool :8085`):** `nicejunjie/Strata-rdna3` (`5a2a4d3`, `q4_lite` + `STRATA_PREFILL_MMQ=ON`) with Heretic-distilled DFlash2 (`--spec 8 --draft-conf 0.35`, `block-input`) and elastic GPU vision (`strata-vision-hip`), 256K `int8` KV, 100% VRAM resident. Measured live: **232-244 tok/s** code, **135-142 tok/s** prose, **144.6 tok/s** at 115K, **5,342 tok/s** prefill at 115K, and **220.2 tok/s** 3-concurrent FIFO aggregate.

## Engine diversity and open-silicon roadmap

- **Single-card MoE benchmarks (3B active):** `Qwen3.6-35B-A3B` reached 259 tok/s on `hipfire` (`mq4r`) and 155 chat / 535 edit tok/s on `llama.cpp` (`rdna-boosts` + MTP 3 + n-gram). `Inkling 2 Mini` on `Nib` v0.5.0 with DSpark MTP and sparse pages reached 178 to 222 tok/s single-stream (271.5 tok/s aggregate across 2 slots).
- **Dense coding models (27B):** `hipfire` v0.4.5 with own MTP head tripled prefill speed over `llama.cpp` (2,243 vs 754 tok/s at 21k prompt) and lifted deep-context decode at 100k tokens from 29 to 77 tok/s.
- **Hybrid Mamba-2 MoE (1M context):** Tiny KV cache footprint (~4 to 5 MiB per 1k tokens) enables 4 x 262k slots on a single 24 to 32 GB card (`Nemotron 3.5 Lightning 30B-A3B`: 190 chat / 720 edit tok/s).
- **Phased sovereign compute roadmap (Phase 0 Live to Phase 3b):** Scaling from live Phase 0 on UM890 Pro (`1x Blackhole p150a` brain + `1x RX 7900 XTX` specialists) to **Phase 1 (Mid Jan 2027)** dedicated AMD EPYC 7532 + Gigabyte MZ32-AR0 rig (`2x p150a` 64 GB with 4x 800G QSFP-DD cross DACs + `2x RX 7900 XTX` 48 GB + 128 GB 8-channel ECC + dual 1200 W ATX 3.1 PSUs), **Phase 2 (Feb 2027)** cloud-independent local orchestration (`+ 1x Mac Studio M5 Ultra 256 GB`), **Phase 3a** EPYC expansion (`4x p150a` 128 GB 2x2 mesh + `2x 7900 XTX` + 256 GB ECC), and **Phase 3b** dual Mac Studio EXO cluster (`512 GB` unified memory over TB5 RDMA) ([full phased build guide](https://github.com/duycaoxyz/sovereign-ai-stack/blob/main/docs/tenstorrent-epyc-build.md)).
