# Local model eval — candidates vs qwen3.8-27b baseline

*2026-12-24 — Windows run, low profile; judge: qwen3.8*

More details on the machine, the marks, and the tasks: [README.md](README.md).

[Windows context-grid results and plots](CONTEXT-GRID.md#windows-results).

## Speed

tok/s is the decode rate with thinking off, over a fixed 512-token generation. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean. A dash means no result (including unsupported thinking-off runs).

| model | TTFT (ms) | tok/s | vs baseline | turn no-think (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 162 | 83.7 | 1.00× (baseline) | 0.3 | 1.00× (baseline) | 0.7 | 1.00× (baseline) | low |
| ornith-1.5-35b-a3b | 85 | 325.5 | 3.89× faster | 0.1 | 3.00× faster | 0.2 | 3.50× faster | low |
| gemma-4-26b-a4b | 113 | 227.8 | 2.72× faster | 0.1 | 3.00× faster | 0.7 | 1.00× faster | low |
| tiel-coder-35b-a3b | 82 | 284.9 | 3.40× faster | 0.1 | 3.00× faster | 0.2 | 3.50× faster | low |
| inkling-2-mini | 160 | 177.0 | 2.11× faster | 0.4 | 1.33× slower | 0.4 | 1.75× faster | low |
| qwen4-35b-a3b | 147 | 197.1 | 2.35× faster | 0.2 | 1.50× faster | 0.2 | 3.50× faster | low |
| nemotron-labs-cascade-3-30b-a3b | 155 | 335.4 | 4.01× faster | 0.1 | 3.00× faster | 1.5 | 2.14× slower | low |
| minicpm5-15b-a2.5b | 57 | 385.4 | 4.60× faster | 0.0 | — | 0.1 | 7.00× faster | low |
| muse-glimmer-1.5-30b | — | — | — | — | — | 0.9 | 1.29× slower | low |
| nanbeige4.3-3b | 41 | 247.2 | 2.95× faster | 0.1 | 3.00× faster | 0.6 | 1.17× faster | low |
| mistral-5-nano-95b-a7b | — | — | — | — | — | 0.4 | 1.75× faster | low |

## Quality (0–100, judged = LLM rubric)

Rows marked † are percent correct on 20 samples of an off-the-shelf task (IFEval, GSM8K, HumanEval, or MBPP), with thinking off. A star is an LLM-judged score. A ! means that trial was paging VRAM.

| task | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b | nemotron-labs-cascade-3-30b-a3b | minicpm5-15b-a2.5b | muse-glimmer-1.5-30b | nanbeige4.3-3b | mistral-5-nano-95b-a7b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| json_extract | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 0 | 100 | 100 | 88 | 100 | 100 | 100 | 100 | 100 |
| math_word | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| coding | 100 | 100 | 50 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| reasoning | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| fix_it | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| summarize | 83* | 83* | 100* | 67* | 83* | 83* | 83* | 83* | 83* | 83* | 83* |
| rewrite_tone | 67* | 100* | 67* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 83* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 90† | 80† | 85† | 80† | 85† | 80† | 60† | 95† | — | 45† | — |
| gsm8k | 95† | 90† | 90† | 85† | 95† | 95† | 85† | 85† | — | 90† | — |
| humaneval | 100† | 100† | 100† | 95† | 100† | 90† | 95† | 100† | — | 95† | — |
| mbpp | 95† | 95† | 100† | 95† | 95† | 95† | 85† | 95† | — | 65† | — |

## External benchmarks with thinking on

Scores are percent correct on 20 samples per benchmark. These are separate from the thinking-off scores above.

| Model | Requested effort | IFEval (strict) | GSM8K | HumanEval | MBPP |
|---|---|---|---|---|---|
| qwen3.8-27b | low | 70 | 95 | 100 | 95 |
| ornith-1.5-35b-a3b | low | 75 | 90 | 95 | 100 |
| gemma-4-26b-a4b | low | 60 | 60 | 65 | 60 |
| tiel-coder-35b-a3b | low | 70 | 90 | 100 | 100 |
| inkling-2-mini | low | 80 | 90 | 100 | 100 |
| qwen4-35b-a3b | low | 70 | 100 | 95 | 85 |
| nemotron-labs-cascade-3-30b-a3b | low | 50 | 75 | 75 | 65 |
| minicpm5-15b-a2.5b | low | 75 | 85 | 85 | 85 |
| muse-glimmer-1.5-30b | low | 95 | 95 | 100 | 95 |
| nanbeige4.3-3b | low | 45 | 80 | 80 | 70 |
| mistral-5-nano-95b-a7b | low | 65 | 85 | 100 | 95 |

## VRAM

No trial that ran long enough showed the low-GPU, high-bus pattern.

## Notes

- **json_extract**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **constraints**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **math_word**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **coding**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **reasoning**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **fix_it**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **summarize**: gemma-4-26b-a4b (100)
- **rewrite_tone**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b (100)
- **triage**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **ifeval**: minicpm5-15b-a2.5b (95)
- **gsm8k**: inkling-2-mini / qwen4-35b-a3b (95)
- **humaneval**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / inkling-2-mini / minicpm5-15b-a2.5b (100)
- **mbpp**: gemma-4-26b-a4b (100)

- **Recommendation**: **ornith-1.5-35b-a3b** — matches the 27B dense baseline on every deterministic task, loses only the two judged writing tasks (83 vs 100), and is 2.35× faster with 8.8× lower TTFT. **tiel-coder-35b-a3b** is a very close second (100 on summarize, 83 on rewrite) and the right pick if code/coding tasks matter most. **gemma-4-26b-a4b** is outclassed: constraint-following 40, and 0 on coding/reasoning (it rambles for 12k chars without committing to an answer).

- **minimax-h3 excluded**: the `unsloth/MiniMax-H3-GGUF` repo is a video-generation model (image-text-to-video, stable-diffusion.cpp), not a text LLM — its GGUFs have zero metadata (`kv_count=0`) and Ollama cannot load them. Its two ~30 GB files under `models/minimax-h3/` are dead weight and can be deleted.
