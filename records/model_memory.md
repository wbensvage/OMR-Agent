# Model memory

> Note (user, 2026-11-13): the experiment metrics from the predecessor projects (pdf2abc/fapvar) are all obsolete and must not be cited. Only their data and code are reused.

## Scale estimate (2026-11-12, estimate, not written as code)
- PDMX pages ≈ 1.4k chars; 63k pages ≈ 30–50M BPE tokens. If the 1M arrives, about +250k piano pages.
- Suggestions: build our own decoder of 20–60M params (80–200M if the 1M arrives); fine-tune MuSViT rather than train an encoder; full fine-tuning of NotaGen-X (516M) is not worth it.

## Candidate experiment lines
- A: MuSViT (top layers unfrozen or LoRA) + our own 20–60M ABC decoder (main line, directly comparable to Legato)
- B: MuSViT + NotaGen-small/medium (LoRA + trainable gated cross-attention + anti-exposure-bias training): does a symbolic-music LM prior help?
- C: baselines: SMT++ fine-tuned on PDMX, Legato zero-shot, optional Qwen2.5-VL-3B LoRA

## New local C feasibility results (2026-11-13)

Actual measurements from omr_agent, not predecessor-project experiment numbers.
See [C_validation_results.md](C_validation_results.md) for protocol, scopes and runs.

- RTX 2080 8 GB runs copista 28m/2m and full fp16 rokot-2B; homr ran on CPU.
  273 page predictions + 96 actual sampled system candidates collected.
- Current fixed combined judge does not meet H1/H3 gates; N4 recovers 10.8% of
  event-metric oracle gain (33.1% on OMR-NED). A constructed clef/transposition
  loophole gets a perfect reward despite completely wrong pitches.
- Prioritise semantic visual alignment, calibrated signals and boundary-preserving
  data before RLVR. These are feasibility probes, not leaderboard results.
