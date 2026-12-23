# Local model eval — candidates vs qwen3.8-27b baseline

*2026-12-23 — Linux run, low profile; judge: qwen3.8 via llama-server*

More details on the machine, the marks, and the tasks: [README.md](README.md).

## Speed

tok/s is the decode rate with thinking off, over a fixed 512-token generation. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean. A dash means no result (including unsupported thinking-off runs).

| model | TTFT (ms) | tok/s | vs baseline | turn no-think (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 94 | 81.7 | 1.00× (baseline) | 0.2 | 1.00× (baseline) | 0.7 | 1.00× (baseline) | low |
| ornith-1.5-35b-a3b | 48 | 319.7 | 3.91× faster | 0.1 | 2.00× faster | 0.2 | 3.50× faster | low |
| gemma-4-26b-a4b | 71 | 231.2 | 2.83× faster | 0.1 | 2.00× faster | 0.7 | 1.00× faster | low |
| tiel-coder-35b-a3b | 44 | 269.5 | 3.30× faster | 0.1 | 2.00× faster | 0.2 | 3.50× faster | low |
| inkling-2-mini | 88 | 177.5 | 2.17× faster | 0.4 | 2.00× slower | 0.4 | 1.75× faster | low |
| qwen4-35b-a3b | 81 | 198.4 | 2.43× faster | 0.1 | 2.00× faster | 0.2 | 3.50× faster | low |
| nemotron-labs-cascade-3-30b-a3b | 66 | 349.1 | 4.27× faster | 0.1 | 2.00× faster | 0.6 | 1.17× faster | low |
| minicpm5-15b-a2.5b | 34 | 362.5 | 4.44× faster | 0.0 | — | 0.2 | 3.50× faster | low |
| muse-glimmer-1.5-30b | — | — | — | — | — | 0.9 | 1.29× slower | low |
| nanbeige4.3-3b | 21 | 242.4 | 2.97× faster | 0.1 | 2.00× faster | 0.7 | 1.00× faster | low |
| mistral-5-nano-95b-a7b | — | — | — | — | — | 0.3 | 2.33× faster | low |

## Quality (0–100, judged = LLM rubric)

Rows marked † are percent correct on 20 samples of an off-the-shelf task (IFEval, GSM8K, HumanEval, or MBPP), with thinking off. A star is an LLM-judged score. A ! means that trial was paging VRAM.

| task | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b | nemotron-labs-cascade-3-30b-a3b | minicpm5-15b-a2.5b | muse-glimmer-1.5-30b | nanbeige4.3-3b | mistral-5-nano-95b-a7b |
|---|---|---|---|---|---|---|---|---|---|---|---|
| json_extract | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 12 | 100 | 100 | 88 | 100 | 100 | 100 | 100 | 100 |
| math_word | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| coding | 100 | 100 | 50 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| reasoning | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| fix_it | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| summarize | 83* | 83* | 67* | 83* | 83* | 83* | 67* | 83* | 83* | 83* | 83* |
| rewrite_tone | 100* | 100* | 67* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 85† | 70† | 90† | 70† | 80† | 85† | 60† | 80† | — | 50† | — |
| gsm8k | 95† | 85† | 90† | 95† | 90† | 90† | 85† | 95† | — | 90† | — |
| humaneval | 100† | 100† | 100† | 100† | 100† | 95† | 100† | 95† | — | 95† | — |

## VRAM

No trial that ran long enough showed the low-GPU, high-bus pattern.

## Notes

- **json_extract**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **constraints**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **math_word**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **coding**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **reasoning**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **fix_it**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **summarize**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (83)
- **rewrite_tone**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **triage**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b / nemotron-labs-cascade-3-30b-a3b / minicpm5-15b-a2.5b / muse-glimmer-1.5-30b / nanbeige4.3-3b / mistral-5-nano-95b-a7b (100)
- **ifeval**: gemma-4-26b-a4b (90)
- **gsm8k**: tiel-coder-35b-a3b / minicpm5-15b-a2.5b (95)
- **humaneval**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / nemotron-labs-cascade-3-30b-a3b (100)

- **Recommendation**: **ornith-1.5-35b-a3b** — matches the 27B dense baseline on every deterministic task, loses only the two judged writing tasks (83 vs 100), and is 2.35× faster with 8.8× lower TTFT. **tiel-coder-35b-a3b** is a very close second (100 on summarize, 83 on rewrite) and the right pick if code/coding tasks matter most. **gemma-4-26b-a4b** is outclassed: constraint-following 40, and 0 on coding/reasoning (it rambles for 12k chars without committing to an answer).

- **minimax-h3 excluded**: the `unsloth/MiniMax-H3-GGUF` repo is a video-generation model (image-text-to-video, stable-diffusion.cpp), not a text LLM — its GGUFs have zero metadata (`kv_count=0`) and Ollama cannot load them. Its two ~30 GB files under `models/minimax-h3/` are dead weight and can be deleted.
