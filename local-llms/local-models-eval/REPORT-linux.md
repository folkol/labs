# Local model eval — candidates vs qwen3.8-27b baseline

*2026-11-22 — Linux run*

[Latest comparisons](README.md#windows-results) · [Hardware, scoring, and tasks](EVAL-GUIDE.md)

## Speed

tok/s is the decode rate with thinking off, over a fixed 512-token generation. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean. A dash means no result (including unsupported thinking-off runs).

| model | TTFT (ms) | tok/s | vs baseline | turn no-think (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 102 | 79.8 | 1.00× (baseline) | 0.2 | 1.00× (baseline) | 0.8 | 1.00× (baseline) | medium |
| ornith-1.5-35b-a3b | 62 | 288.6 | 3.62× faster | 0.1 | 2.00× faster | 0.2 | 4.00× faster | medium |
| gemma-4-26b-a4b | 104 | 204.8 | 2.57× faster | 0.1 | 2.00× faster | 0.8 | 1.00× faster | medium |
| tiel-coder-35b-a3b | 49 | 263.4 | 3.30× faster | 0.1 | 2.00× faster | 0.2 | 4.00× faster | medium |
| inkling-2-mini | 93 | 95.1 | 1.19× faster | 0.6 | 3.00× slower | 1.1 | 1.38× slower | medium |

## Quality (0–100, judged = LLM rubric)

External scores are percent correct on 20 samples. † means thinking off. A star marks a judged score; ! flags possible paging in the trial monitor.

| task | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini |
|---|---|---|---|---|---|
| json_extract | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 0 | 100 | 100 |
| math_word | 100 | 100 | 100 | 100 | 100 |
| coding | 100 | 100 | 100 | 100 | 100 |
| reasoning | 100 | 100 | 100 | 100 | 100 |
| fix_it | 100 | 100 | 100 | 100 | 100 |
| summarize | 83* | 67* | 83* | 83* | 83* |
| rewrite_tone | 67* | 100* | 67* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* |
| ifeval | 90† | 80† | 90† | 85† | 70† |
| gsm8k | 95† | 90† | 90† | 95† | 90† |
| humaneval | 100† | 100† | 100† | 95† | 100† |

## VRAM

**16K suite:** The GPU/bus monitor flagged 0 of 40 recorded trial summaries for possible paging. Short trials may have no reading. This check does not cover the context grid.

**Separate [Windows llama-server grid](CONTEXT-GRID.md#windows-results), December 2026:** At 64K occupied, Nanbeige took 8.1 s at 144K maximum and 1,092 s at 160K. At 208K maximum Windows reported 29.6 GiB dedicated and 9.4 GiB shared GPU memory. At 32K occupied, Qwen3.8 went from 5.5 s at 128K maximum to 355 s at 256K. These slowdowns are consistent with memory pressure, not direct measurements of bus traffic.
