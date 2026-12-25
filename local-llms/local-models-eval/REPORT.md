# Local model eval — candidates vs qwen3.8-27b baseline

*2026-11-22 — RTX 5090 32 GB, Ollama 0.40.16, 3 runs, best-of-3 per task, 3 LLM-judged (judge: qwen3.8)*

[Latest comparisons](README.md#windows-results) · [Hardware, scoring, and tasks](EVAL-GUIDE.md)

## Speed

tok/s is the decode rate with thinking off, over a fixed 512-token generation. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean. A dash means no result (including unsupported thinking-off runs).

| model | TTFT (ms) | tok/s | vs baseline | turn no-think (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 1446 | 66.3 | 1.00× (baseline) | 0.3 | 1.00× (baseline) | 1.0 | 1.00× (baseline) | medium |
| ornith-1.5-35b-a3b | 156 | 201.6 | 3.04× faster | 0.2 | 1.50× faster | 0.3 | 3.33× faster | medium |
| gemma-4-26b-a4b | 1547 | 129.6 | 1.95× faster | 0.2 | 1.50× faster | 1.2 | 1.20× slower | medium |
| tiel-coder-35b-a3b | 103 | 211.9 | 3.20× faster | 0.2 | 1.50× faster | 0.3 | 3.33× faster | medium |
| inkling-2-mini | 235 | 34.3 | 1.93× slower | 2.2 | 7.33× slower | 2.1 | 2.10× slower | medium |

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
| summarize | 67* | 83* | 83* | 83* | 83* |
| rewrite_tone | 100* | 100* | 67* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* |
| ifeval | 85† | 80† | 90† | 90† | 70† |
| gsm8k | 95† | 90† | 90† | 90† | 85† |
| humaneval | 100† | 100† | 100† | 90† | 95† |

## VRAM

**16K suite:** The GPU/bus monitor flagged 0 of 46 recorded trial summaries for possible paging. Short trials may have no reading. This check does not cover the context grid.

**Separate [Windows llama-server grid](CONTEXT-GRID.md#windows-results), December 2026:** At 64K occupied, Nanbeige took 8.1 s at 144K maximum and 1,092 s at 160K. At 208K maximum Windows reported 29.6 GiB dedicated and 9.4 GiB shared GPU memory. At 32K occupied, Qwen3.8 went from 5.5 s at 128K maximum to 355 s at 256K. These slowdowns are consistent with memory pressure, not direct measurements of bus traffic.
