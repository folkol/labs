# Local model eval — candidates vs qwen3.8-27b baseline

*2026-12-24 — Windows run, high profile; judge: qwen3.8; agent tests added 2026-12-25; low-effort speed probes added 2026-12-26*

[Latest comparisons](README.md#windows-results) · [Hardware, scoring, and tasks](EVAL-GUIDE.md)

## Speed

Mode applies to TTFT, decode (512-token cap) and the comparison edit. Where thinking off is unsupported, `low` marks a low-effort measurement, including reasoning. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean. A dash means no result (including unsupported thinking-off runs).

| model | mode | TTFT (ms) | tok/s | vs baseline | comparison edit (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | off | 154 | 83.9 | 1.00× (baseline) | 0.3 | 1.00× (baseline) | 1.2 | 1.00× (baseline) | xhigh |
| ornith-1.5-35b-a3b | off | 93 | 326.1 | 3.89× faster | 0.1 | 3.00× faster | 0.2 | 6.00× faster | high |
| gemma-4-26b-a4b | off | 121 | 226.3 | 2.70× faster | 0.1 | 3.00× faster | 0.7 | 1.71× faster | high |
| tiel-coder-35b-a3b | off | 86 | 280.2 | 3.34× faster | 0.1 | 3.00× faster | 0.2 | 6.00× faster | high |
| inkling-2-mini | off | 160 | 175.3 | 2.09× faster | 0.4 | 1.33× slower | 0.6 | 2.00× faster | high |
| qwen4-35b-a3b | off | 145 | 193.6 | 2.31× faster | 0.2 | 1.50× faster | 0.2 | 6.00× faster | high |
| nemotron-labs-cascade-3-30b-a3b | off | 613 | 330.8 | 3.94× faster | 0.1 | 3.00× faster | 0.4 | 3.00× faster | high |
| minicpm5-15b-a2.5b | off | 67 | 375.5 | 4.48× faster | 0.0 | — | 0.1 | 12.00× faster | high |
| muse-glimmer-1.5-30b | low | 107 | 86.6 | 1.03× faster | 0.9 | 3.00× slower | 2.0 | 1.67× slower | high |
| nanbeige4.3-3b | off | 39 | 243.0 | 2.90× faster | 0.1 | 3.00× faster | 0.6 | 2.00× faster | high |
| mistral-5-nano-95b-a7b | low | 184 | 189.0 | 2.25× faster | 0.4 | 1.33× slower | 0.4 | 3.00× faster | high |

## Quality (0–100, judged = LLM rubric)

External scores are percent correct on 20 samples. † means thinking off. A star marks a judged score; ! flags possible paging in the trial monitor.

‡ marks thinking on at the indicated effort. For models without an off mode, both comparison matrices use the measured `low` score. See below for the profile-specific scores.

| task | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b | nemotron-labs-cascade-3-30b-a3b | minicpm5-15b-a2.5b | muse-glimmer-1.5-30b | nanbeige4.3-3b | mistral-5-nano-95b-a7b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| json_extract | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 12 | 100 | 100 | 88 | 100 | 100 | 100 | 100 | 100 |
| math_word | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| coding | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| reasoning | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| fix_it | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| summarize | 67* | 83* | 83* | 83* | 83* | 83* | 83* | 83* | 83* | 83* | 83* |
| rewrite_tone | 67* | 100* | 67* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 83* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 90† | 80† | 85† | 80† | 85† | 80† | 60† | 95† | 95‡ (low) | 45† | 65‡ (low) |
| gsm8k | 95† | 90† | 90† | 85† | 95† | 95† | 85† | 85† | 95‡ (low) | 90† | 85‡ (low) |
| humaneval | 100† | 100† | 100† | 95† | 100† | 90† | 95† | 100† | 100‡ (low) | 95† | 100‡ (low) |
| mbpp | 95† | 95† | 100† | 95† | 95† | 95† | 85† | 95† | 95‡ (low) | 65† | 95‡ (low) |

## External benchmarks with thinking on

Percent correct on 20 samples per benchmark at this profile’s requested effort.

| Model | Requested effort | IFEval (strict) | GSM8K | HumanEval | MBPP |
|---|---|---|---|---|---|
| qwen3.8-27b | xhigh | 75 | 90 | 95 | 90 |
| ornith-1.5-35b-a3b | high | 80 | 90 | 100 | 100 |
| gemma-4-26b-a4b | high | 60 | 60 | 75 | 65 |
| tiel-coder-35b-a3b | high | 70 | 90 | 100 | 95 |
| inkling-2-mini | high | 80 | 90 | 90 | 90 |
| qwen4-35b-a3b | high | 65 | 95 | 95 | 90 |
| nemotron-labs-cascade-3-30b-a3b | high | 65 | 90 | 70 | 75 |
| minicpm5-15b-a2.5b | high | 65 | 80 | 80 | 85 |
| muse-glimmer-1.5-30b | high | 60 | 90 | 95 | 95 |
| nanbeige4.3-3b | high | 55 | 75 | 70 | 90 |
| mistral-5-nano-95b-a7b | high | 80 | 85 | 100 | 95 |

### Agent tests

**Smoke tests, not a software engineering ranking.** A pass means the model completed one small task within the call and token limits. Each model gets one `low` attempt, shared across profiles. Times include tools and Docker checks.

- **Tool chain:** make three dependent calls and return the correct team name.
- **Repository:** fix two Python modules that parse and format comma-separated strings. Pass public and hidden tests.
- **Recovery:** use a failing test to infer a billing rule, edit the code, rerun and pass hidden checks.
- **Code 4K / 32K:** find three rules in a synthetic manual and implement the same one-line arithmetic function at both lengths. This tests retrieval, not understanding a large repository. [Scoring details](EVAL-GUIDE.md#agent-tests).

| Model | Tool chain | Repository | Recovery | Code 4K | Code 32K |
|---|---:|---:|---:|---:|---:|
| qwen3.8-27b | Pass 3.5s | Pass 7.9s | Pass 8.2s | Pass 4.1s | Pass 14.7s |
| ornith-1.5-35b-a3b | Pass 1.3s | Pass 3.8s | Pass 5.5s | Pass 1.8s | Pass 4.9s |
| gemma-4-26b-a4b | Pass 2.1s | Pass 13.2s | Pass 6.2s | **Fail** 10.3s | **Fail** 14.3s |
| tiel-coder-35b-a3b | Pass 1.4s | Pass 7.0s | Pass 3.8s | Pass 1.5s | Pass 4.4s |
| inkling-2-mini | Pass 1.7s | Pass 3.5s | Pass 4.3s | Pass 4.3s | Pass 13.6s |
| qwen4-35b-a3b | Pass 1.5s | Pass 3.8s | Pass 2.8s | Pass 1.6s | Pass 5.3s |
| nemotron-labs-cascade-3-30b-a3b | Pass 1.5s | **Fail** 13.9s | Pass 3.4s | **Fail** 6.5s | **Fail** 9.5s |
| minicpm5-15b-a2.5b | Pass 0.9s | Pass 2.9s | Pass 2.7s | **Fail** 5.9s | Pass 9.3s |
| muse-glimmer-1.5-30b | Pass 3.4s | Pass 6.4s | Pass 5.7s | Pass 3.3s | Pass 10.9s |
| nanbeige4.3-3b | Pass 1.7s | Pass 6.8s | Pass 5.7s | **Fail** 10.3s | **Fail** 23.1s |
| mistral-5-nano-95b-a7b | Pass 1.4s | Pass 3.6s | Pass 4.5s | Pass 2.4s | Pass 9.2s |

## Assisted coding (separate Windows run)

[December 25–26, 2026: all 220 sessions](REPORT-assisted.md). Glimmer and Mistral Nano each finished 20/20 tasks with at most two ordinary corrections, Inkling 19/20 and Qwen3.8 18/20. This used a separate low-effort shell/edit agent, not a comparison of profiles.

## VRAM

**16K suite:** The GPU/bus monitor flagged 0 of 134 recorded trial summaries for possible paging. Short trials may have no reading. This check does not cover the context grid.

**Separate [Windows llama-server grid](CONTEXT-GRID.md#windows-results), December 2026:** At 64K occupied, Nanbeige took 8.1 s at 144K maximum and 1,092 s at 160K. At 208K maximum Windows reported 29.6 GiB dedicated and 9.4 GiB shared GPU memory. At 32K occupied, Qwen3.8 went from 5.5 s at 128K maximum to 355 s at 256K. These slowdowns are consistent with memory pressure, not direct measurements of bus traffic.
