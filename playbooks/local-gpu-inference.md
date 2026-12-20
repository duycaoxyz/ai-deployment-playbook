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

## Live dual-card layout (Phase 0, Dec 2026: Blackhole `p150a` + RX 7900 XTX)

- **Card B (Tenstorrent Blackhole `p150a` 32 GB, TB5/USB4, `:8082` + `llm-pool :8085`):** 1M-context Hermes main brain on bare-metal `tt-lab-qwen4` (`OpenUncensored/Qwen4-35B-A3B-Uncensored`, 120 Tensix tiles, 1M BFP8 KV, MTP <= 262K, 21.1 GB int8 n-gram table, 4 GiB host prefix cache). Measured live at **1350 MHz / 54-60 W / 65 C**: **134.9 tok/s** code, **3,398 tok/s** prefill, **102-107 tok/s** live at **187K context**, and **2,348+ runs / 0 faults**. Standalone custom-kernel TTNN v7 port for `Muse-Glimmer-1.5-30B` + native 5-layer DFlash2 on one `p150a` (`512K` context, fused 36/64/104-core L1 kernels, `156.5 tok/s` peak, `58.0 tok/s` @ 16K, `28.8x` LCP TTFT, zero-overhead GGUF LoRA abliteration): [muse-glimmer-1.5-p150a](https://github.com/duycaoxyz/muse-glimmer-1.5-p150a).
- **Card A (AMD RX 7900 XTX 24 GB, OCuLink, `:8080` / `:8089` + `llm-pool :8085`):** Boot-enabled multimodal (image + video) and 6-slot continuous-batch coding lane on upstream `ggml-org/llama.cpp` (`e922afc`, ROCm 7.2.4, HIP graphs + MMQ MFMA) serving `AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-Q4_K_M` + Meta INT4 DFlash-2 (`n_max=15`) + `mmproj-Q8_0` (`262K` unified `q4_0` KV). Measured live: **74.3 tok/s** 1x code decode (**2.0x** over non-speculative), **109.1 tok/s** 6x aggregate, **919 tok/s** 6K prefill. Swaps on demand to the 8-service `card-c-tools` specialist stack or `comfyui-c`.
- **Prior dual-RX 7900 XTX ROCm 7.2.4 baseline (kept for reference):** Card A ran `rdna-boosts` (`SMX4_L-V2`, **111-121 tok/s** short, **88.4 tok/s** @ 65K) and Card B ran `Strata-rdna3` (`q4_lite` + Heretic DFlash2 + elastic GPU vision, **232-244 tok/s** code, **144.6 tok/s** @ 115K, **5,342 tok/s** prefill, **220.2 tok/s** 3-conc FIFO agg).

## Engine diversity and open-silicon roadmap

- **Single-card MoE benchmarks (3B active):** `Qwen3.6-35B-A3B` reached 259 tok/s on `hipfire` (`mq4r`) and 155 chat / 535 edit tok/s on `llama.cpp` (`rdna-boosts` + MTP 3 + n-gram). `Inkling 2 Mini` on `Nib` v0.5.0 with DSpark MTP and sparse pages reached 178 to 222 tok/s single-stream (271.5 tok/s aggregate across 2 slots).
- **Dense coding models (27B):** `hipfire` v0.4.5 with own MTP head tripled prefill speed over `llama.cpp` (2,243 vs 754 tok/s at 21k prompt) and lifted deep-context decode at 100k tokens from 29 to 77 tok/s.
- **Hybrid Mamba-2 MoE (1M context):** Tiny KV cache footprint (~4 to 5 MiB per 1k tokens) enables 4 x 262k slots on a single 24 to 32 GB card (`Nemotron 3.5 Lightning 30B-A3B`: 190 chat / 720 edit tok/s).
- **Phased sovereign compute roadmap (Phase 0 Live to Phase 3b):** Scaling from live Phase 0 on UM890 Pro (`1x Blackhole p150a` brain + `1x RX 7900 XTX` specialists) to **Phase 1 (Mid Jan 2027)** dedicated AMD EPYC 7532 + Gigabyte MZ32-AR0 rig (`2x p150a` 64 GB with 4x 800G QSFP-DD cross DACs + `2x RX 7900 XTX` 48 GB + 128 GB 8-channel ECC + dual 1200 W ATX 3.1 PSUs), **Phase 2 (Feb 2027)** cloud-independent local orchestration (`+ 1x Mac Studio M5 Ultra 256 GB`), **Phase 3a** EPYC expansion (`4x p150a` 128 GB 2x2 mesh + `2x 7900 XTX` + 256 GB ECC), and **Phase 3b** dual Mac Studio EXO cluster (`512 GB` unified memory over TB5 RDMA) ([full phased build guide](https://github.com/duycaoxyz/sovereign-ai-stack/blob/main/docs/tenstorrent-epyc-build.md)).
