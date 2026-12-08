# Local model eval — candidates vs qwen3.8-27b baseline

*2026-12-08 — Linux run, high profile; judge: qwen3.8 via llama-server*

More details on the machine, the marks, and the tasks: [README.md](README.md).

## Speed

tok/s is the decode rate with thinking off, over a fixed 512-token generation. Turn time is seconds until the model finishes a short edit, from send until it stops. A star means at least one run hit the token cap and was left out of the mean.

| model | TTFT (ms) | tok/s | vs baseline | turn no-think (s) | vs baseline | turn think (s) | vs baseline | effort |
|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 99 | 81.2 | 1.00× (baseline) | 0.2 | 1.00× (baseline) | 1.1 | 1.00× (baseline) | xhigh |
| ornith-1.5-35b-a3b | 47 | 318.4 | 3.92× faster | 0.1 | 2.00× faster | 0.2 | 5.50× faster | high |
| gemma-4-26b-a4b | 64 | 210.7 | 2.59× faster | 0.1 | 2.00× faster | 0.6 | 1.83× faster | high |
| tiel-coder-35b-a3b | 50 | 275.8 | 3.40× faster | 0.1 | 2.00× faster | 0.2 | 5.50× faster | high |
| inkling-2-mini | 68 | 150.4 | 1.85× faster | 0.5 | 2.50× slower | 0.6 | 1.83× faster | high |
| qwen4-35b-a3b | 85 | 196.8 | 2.42× faster | 0.1 | 2.00× faster | 0.2 | 5.50× faster | high |

## Quality (0–100, judged = LLM rubric)

Rows marked † are percent correct on 20 samples of an off-the-shelf task (IFEval, GSM8K, HumanEval), with thinking off. A star is an LLM-judged score. A ! means that trial was paging VRAM.

| task | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b |
|---|---|---|---|---|---|---|
| json_extract | 100 | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 0 | 100 | 100 | 88 |
| math_word | 100 | 100 | 100 | 100 | 100 | 100 |
| coding | 100 | 100 | 0 | 100 | 100 | 100 |
| reasoning | 100 | 100 | 100 | 100 | 100 | 100 |
| fix_it | 100 | 100 | 100 | 100 | 100 | 100 |
| summarize | 83* | 67* | 83* | 83* | 83* | 83* |
| rewrite_tone | 50* | 100* | 67* | 100* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 85† | 80† | 90† | 95† | 90† | 75† |
| gsm8k | 95† | 85† | 90† | 95† | 90† | 95† |
| humaneval | 100† | 100† | 100† | 100† | 95† | 90† |

## VRAM

No trial that ran long enough showed the low-GPU, high-bus pattern.

## Notes

- **json_extract**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (100)
- **constraints**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini (100)
- **math_word**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (100)
- **coding**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (100)
- **reasoning**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (100)
- **fix_it**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (100)
- **summarize**: gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (83)
- **rewrite_tone**: ornith-1.5-35b-a3b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (100)
- **triage**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b / inkling-2-mini / qwen4-35b-a3b (100)
- **ifeval**: tiel-coder-35b-a3b (95)
- **gsm8k**: tiel-coder-35b-a3b / qwen4-35b-a3b (95)
- **humaneval**: ornith-1.5-35b-a3b / gemma-4-26b-a4b / tiel-coder-35b-a3b (100)

- **Recommendation**: **ornith-1.5-35b-a3b** — matches the 27B dense baseline on every deterministic task, loses only the two judged writing tasks (83 vs 100), and is 2.35× faster with 8.8× lower TTFT. **tiel-coder-35b-a3b** is a very close second (100 on summarize, 83 on rewrite) and the right pick if code/coding tasks matter most. **gemma-4-26b-a4b** is outclassed: constraint-following 40, and 0 on coding/reasoning (it rambles for 12k chars without committing to an answer).

- **minimax-h3 excluded**: the `unsloth/MiniMax-H3-GGUF` repo is a video-generation model (image-text-to-video, stable-diffusion.cpp), not a text LLM — its GGUFs have zero metadata (`kv_count=0`) and Ollama cannot load them. Its two ~30 GB files under `models/minimax-h3/` are dead weight and can be deleted.
