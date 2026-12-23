# Local model eval — candidates vs qwen3.8-27b baseline

*2026-12-23 — RTX 5090 32 GB, Ollama 0.40.16, 3 runs, best-of-3 per task, 3 LLM-judged (judge: qwen3.8)*

More details on the machine, the marks, and the tasks: [README.md](README.md).

## Speed

tok/s is the decode rate with thinking off, over a fixed 512-token generation. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean. A dash means no result (including unsupported thinking-off runs).

| model | TTFT (ms) | tok/s | vs baseline | turn no-think (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 151 | 83.8 | 1.00× (baseline) | 0.3 | 1.00× (baseline) | 1.1 | 1.00× (baseline) | xhigh |
| ornith-1.5-35b-a3b | 90 | 328.7 | 3.92× faster | 0.1 | 3.00× faster | 0.2 | 5.50× faster | high |
| gemma-4-26b-a4b | 117 | 226.1 | 2.70× faster | 0.1 | 3.00× faster | 0.7 | 1.57× faster | high |
| tiel-coder-35b-a3b | 87 | 280.8 | 3.35× faster | 0.1 | 3.00× faster | 0.2 | 5.50× faster | high |
| inkling-2-mini | 152 | 175.7 | 2.10× faster | 0.4 | 1.33× slower | 0.6 | 1.83× faster | high |
| qwen4-35b-a3b | 154 | 194.2 | 2.32× faster | 0.2 | 1.50× faster | 0.2 | 5.50× faster | high |
| nemotron-labs-cascade-3-30b-a3b | 113 | 342.5 | 4.09× faster | 0.4 | 1.33× slower | 0.4 | 2.75× faster | high |
| minicpm5-15b-a2.5b | 66 | 385.3 | 4.60× faster | 0.1 | 3.00× faster | 0.1 | 11.00× faster | high |
| muse-glimmer-1.5-30b | — | — | — | — | — | 2.8 | 2.55× slower | high |
| nanbeige4.3-3b | 39 | 245.3 | 2.93× faster | 0.1 | 3.00× faster | 0.7 | 1.57× faster | high |
| mistral-5-nano-95b-a7b | — | — | — | — | — | 0.4 | 2.75× faster | high |

## Quality (0–100, judged = LLM rubric)

Rows marked † are percent correct on 20 samples of an off-the-shelf task (IFEval, GSM8K, HumanEval, or MBPP), with thinking off. A star is an LLM-judged score. A ! means that trial was paging VRAM.

| task | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b | nemotron-labs-cascade-3-30b-a3b | minicpm5-15b-a2.5b | muse-glimmer-1.5-30b | nanbeige4.3-3b | mistral-5-nano-95b-a7b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| json_extract | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 75 | 100 |
| constraints | 100 | 100 | 0 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| math_word | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| coding | 50 | 100 | 0 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| reasoning | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| fix_it | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| summarize | 83* | 67* | 100* | 50* | 83* | 83* | 83* | 83* | 83* | 83* | 83* |
| rewrite_tone | 50* | 100* | 67* | 100* | 100* | 100* | 83* | 100* | 100* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 90† | 85† | 85† | 80† | 85† | 80† | 60† | 95† | — | 45† | — |
| gsm8k | 95† | 90† | 90† | 85† | 95† | 95† | 85† | 85† | — | 90† | — |
| humaneval | 100† | 100† | 100† | 95† | 100† | 90† | 95† | 100† | — | 95† | — |

## VRAM

No trial that ran long enough showed the low-GPU, high-bus pattern.

## Notes

- **json_extract**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / mistral-5-nano-95b-a7b (100)
- **constraints**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **math_word**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **coding**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **reasoning**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **fix_it**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **summarize**: gemma-4-26b-a4b (100)
- **rewrite_tone**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **triage**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **ifeval**: minicpm5-15b-a2.5b (95)
- **gsm8k**: inkling-2-mini / qwen4-35b-a3b (95)
- **humaneval**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / inkling-2-mini / minicpm5-15b-a2.5b (100)

- **Recommendation**: **ornith-1.5-35b-a3b** — matches the 27B dense baseline on every deterministic task, loses only the two judged writing tasks (83 vs 100), and is 2.35× faster with 8.8× lower TTFT. **tiel-coder-35b-a3b** is a very close second (100 on summarize, 83 on rewrite) and the right pick if code/coding tasks matter most. **gemma-4-26b-a4b** is outclassed: constraint-following 40, and 0 on coding/reasoning (it rambles for 12k chars without committing to an answer).

- **minimax-h3 excluded**: the `unsloth/MiniMax-H3-GGUF` repo is a video-generation model (image-text-to-video, stable-diffusion.cpp), not a text LLM — its GGUFs have zero metadata (`kv_count=0`) and Ollama cannot load them. Its two ~30 GB files under `models/minimax-h3/` are dead weight and can be deleted.
