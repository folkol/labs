# Local model eval — candidates vs qwen3.8-27b baseline

*2026-12-23 — Linux run, high profile; judge: qwen3.8 via llama-server*

[Latest comparisons](README.md#windows-results) · [Hardware, scoring, and tasks](EVAL-GUIDE.md)

## Speed

tok/s is the decode rate with thinking off, over a fixed 512-token generation. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean. A dash means no result (including unsupported thinking-off runs).

| model | TTFT (ms) | tok/s | vs baseline | turn no-think (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 96 | 81.1 | 1.00× (baseline) | 0.2 | 1.00× (baseline) | 1.3 | 1.00× (baseline) | xhigh |
| ornith-1.5-35b-a3b | 47 | 318.6 | 3.93× faster | 0.1 | 2.00× faster | 0.2 | 6.50× faster | high |
| gemma-4-26b-a4b | 66 | 229.3 | 2.83× faster | 0.1 | 2.00× faster | 0.7 | 1.86× faster | high |
| tiel-coder-35b-a3b | 51 | 267.5 | 3.30× faster | 0.1 | 2.00× faster | 0.2 | 6.50× faster | high |
| inkling-2-mini | 98 | 178.1 | 2.20× faster | 0.4 | 2.00× slower | 0.6 | 2.17× faster | high |
| qwen4-35b-a3b | 79 | 199.3 | 2.46× faster | 0.1 | 2.00× faster | 0.2 | 6.50× faster | high |
| nemotron-labs-cascade-3-30b-a3b | 70 | 355.9 | 4.39× faster | 0.1 | 2.00× faster | 0.7 | 1.86× faster | high |
| minicpm5-15b-a2.5b | 34 | 366.3 | 4.52× faster | 0.0 | — | 0.2 | 6.50× faster | high |
| muse-glimmer-1.5-30b | — | — | — | — | — | 3.5 | 2.69× slower | high |
| nanbeige4.3-3b | 21 | 242.5 | 2.99× faster | 0.1 | 2.00× faster | 0.6 | 2.17× faster | high |
| mistral-5-nano-95b-a7b | — | — | — | — | — | 0.4 | 3.25× faster | high |

## Quality (0–100, judged = LLM rubric)

External scores are percent correct on 20 samples. † means thinking off. A star marks a judged score; ! flags possible paging in the trial monitor.

Glimmer and Mistral Nano lack an off mode. This Linux run did not measure their thinking-on external scores; see the [separate Windows measurements](README.md#external-benchmarks).

| task | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b | nemotron-labs-cascade-3-30b-a3b | minicpm5-15b-a2.5b | muse-glimmer-1.5-30b | nanbeige4.3-3b | mistral-5-nano-95b-a7b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| json_extract | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 12 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| math_word | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| coding | 50 | 100 | 0 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| reasoning | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| fix_it | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| summarize | 83* | 67* | 83* | 67* | 83* | 83* | 67* | 83* | 83* | 83* | 83* |
| rewrite_tone | 50* | 100* | 67* | 100* | 100* | 83* | 83* | 100* | 100* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 85† | 70† | 90† | 70† | 80† | 85† | 60† | 80† | — | 50† | — |
| gsm8k | 95† | 85† | 90† | 95† | 90† | 90† | 85† | 95† | — | 90† | — |
| humaneval | 100† | 100† | 100† | 100† | 100† | 95† | 100† | 95† | — | 95† | — |

## VRAM

**16K suite:** The GPU/bus monitor flagged 0 of 78 recorded trial summaries for possible paging. Short trials may have no reading. This check does not cover the context grid.

**Separate [Windows llama-server grid](CONTEXT-GRID.md#windows-results), December 2026:** At 64K occupied, Nanbeige took 8.1 s at 144K maximum and 1,092 s at 160K. At 208K maximum Windows reported 29.6 GiB dedicated and 9.4 GiB shared GPU memory. At 32K occupied, Qwen3.8 went from 5.5 s at 128K maximum to 355 s at 256K. These slowdowns are consistent with memory pressure, not direct measurements of bus traffic.
