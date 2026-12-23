# Local model eval

Speed and quality of local models against a qwen3.8-27b baseline.

## Findings

Latest Windows run: **2026-12-23**, 11 models served by llama-server on an RTX 5090, **115 minutes** end to end. Full results: [low profile](REPORT-low.md) and [high profile](REPORT-high.md). [REPORT.md](REPORT.md) is the older 2026-11-22 run.

- **MiniCPM5 decoded fastest** at 381.5–385.3 tok/s (4.54–4.60× the baseline) and completed the thinking-on edit in 0.2 / 0.1 s. It passed all six deterministic local tasks in both profiles, led IFEval at 95, and tied the baseline at 100 on HumanEval, but scored 85 on GSM8K versus the baseline's 95.
- **Inkling came closest to matching the baseline across the three external benchmarks:** 85 / 95 / 100 versus 90 / 95 / 100 (one fewer correct IFEval answer). It passed all six deterministic local tasks in both profiles and decoded about 2.1× as fast as the baseline, but took longer on the thinking-off edit.
- **Nemotron and Gemma led judged summarization** at 100 in low and high, respectively. Nemotron was second fastest in decode, but scored 60 on IFEval. Gemma scored 0 on both local constraints and coding in both profiles. **Nanbeige** had the lowest TTFT (33 / 39 ms), but the lowest IFEval score (45).
- **Muse Glimmer and Mistral Nano** passed all six deterministic local tasks in both profiles, but their configured templates don't offer a native thinking-off mode, so there are no TTFT, decode, thinking-off edit, or external scores. No trial that ran long enough to assess showed signs of VRAM paging; short trials are inconclusive.

### Speed

Paired values are **low / high**; a single value applies to both. The baseline uses `xhigh` for the high profile. TTFT and decode are measured with thinking off, so differences between profiles in those columns are not effects of reasoning effort.

| Model | TTFT (ms) | Decode (tok/s) | Edit, thinking off (s) | Edit, thinking on (s) |
|---|---|---|---|---|
| qwen3.8-27b | 158 / 151 | 84.1 / 83.8 | 0.3 | 0.6 / 1.1 |
| ornith-1.5-35b-a3b | 85 / 90 | 326.6 / 328.7 | 0.1 | 0.2 |
| gemma-4-26b-a4b | 115 / 117 | 225.5 / 226.1 | 0.1 | 0.7 |
| tiel-coder-35b-a3b | 82 / 87 | 280.6 / 280.8 | 0.1 | 0.2 |
| inkling-2-mini | 155 / 152 | 175.0 / 175.7 | 0.5 / 0.4 | 0.4 / 0.6 |
| qwen4-35b-a3b | 152 / 154 | 194.8 / 194.2 | 0.2 | 0.2 |
| nemotron-labs-cascade-3-30b-a3b | 111 / 113 | 341.5 / 342.5 | 0.1 / 0.4 | 0.9 / 0.4 |
| minicpm5-15b-a2.5b | 94 / 66 | 381.5 / 385.3 | 0.1 | 0.2 / 0.1 |
| muse-glimmer-1.5-30b | — | — | — | 0.9 / 2.8 |
| nanbeige4.3-3b | 33 / 39 | 244.9 / 245.3 | 0.1 | 0.7 |
| mistral-5-nano-95b-a7b | — | — | — | 0.4 |

### External benchmarks

Scores are shared across the two profiles: 20 thinking-off samples per benchmark, so one sample is worth five points. IFEval uses the strict prompt score. See the linked reports for the full local task scores, including the qwen3.8-judged rubric tasks.

| Model | IFEval | GSM8K | HumanEval |
|---|---|---|---|
| qwen3.8-27b | 90 | 95 | 100 |
| ornith-1.5-35b-a3b | 85 | 90 | 100 |
| gemma-4-26b-a4b | 85 | 90 | 100 |
| tiel-coder-35b-a3b | 80 | 85 | 95 |
| inkling-2-mini | 85 | 95 | 100 |
| qwen4-35b-a3b | 80 | 95 | 90 |
| nemotron-labs-cascade-3-30b-a3b | 60 | 85 | 95 |
| minicpm5-15b-a2.5b | 95 | 85 | 100 |
| muse-glimmer-1.5-30b | — | — | — |
| nanbeige4.3-3b | 45 | 90 | 95 |
| mistral-5-nano-95b-a7b | — | — | — |

Inkling 2 Mini is a 26B looped mixture-of-experts model (about 3B active per token) from Thinking Machines Lab, released 2026-11-20. The weights are `thinkingmachines/Inkling-2-Mini`. This eval runs ggml-org's `Inkling-2-Mini-IQ4_NL.gguf`: Pedro Cuenca's conversion, with the NVFP4 experts in layers 0–19 at 4-bit and the other matrices at Q8_0.

### Linux, same PC

Latest Linux run: **2026-12-23**, on Ubuntu 25.10 with the same 11 models as Windows and llama-server for both candidates and judge. Full local task scores and VRAM observations: [low profile](REPORT-linux-low.md) and [high profile](REPORT-linux-high.md). See also the [older 2026-11-22 report](REPORT-linux.md).

- **MiniCPM5 decoded fastest** at 362.5–366.3 tok/s (4.44–4.52× the Linux baseline), completed the thinking-on edit in 0.2 s, and passed all six deterministic local tasks in both profiles. **Nemotron** was second fastest at 349.1–355.9 tok/s. **Nanbeige** had the lowest TTFT at 21 ms.
- **Gemma led IFEval** at 90 versus the baseline's 85 and tied it on HumanEval, but scored 12 on local constraints and 50 / 0 on local coding. **Tiel-Coder and MiniCPM5** matched the baseline's 95 on GSM8K; Tiel-Coder also matched its 100 on HumanEval.
- **TTFT was lower on Linux for all nine models with thinking-off measurements**, but decode speed was mixed. For example, MiniCPM5 started in 34 ms versus 94 / 66 ms on Windows, but decoded more slowly. Each external benchmark used only 20 samples, and the rubric judge used a different backend, so these runs don't isolate the OS's effect on quality.

#### Speed

Paired values are **low / high**; a single value applies to both. The baseline uses `xhigh` for the high profile. Edit times are rounded to one decimal place (`0.0` is a rounded measurement).

| Model | TTFT (ms) | Decode (tok/s) | Edit, thinking off (s) | Edit, thinking on (s) |
|---|---|---|---|---|
| qwen3.8-27b | 94 / 96 | 81.7 / 81.1 | 0.2 | 0.7 / 1.3 |
| ornith-1.5-35b-a3b | 48 / 47 | 319.7 / 318.6 | 0.1 | 0.2 |
| gemma-4-26b-a4b | 71 / 66 | 231.2 / 229.3 | 0.1 | 0.7 |
| tiel-coder-35b-a3b | 44 / 51 | 269.5 / 267.5 | 0.1 | 0.2 |
| inkling-2-mini | 88 / 98 | 177.5 / 178.1 | 0.4 | 0.4 / 0.6 |
| qwen4-35b-a3b | 81 / 79 | 198.4 / 199.3 | 0.1 | 0.2 |
| nemotron-labs-cascade-3-30b-a3b | 66 / 70 | 349.1 / 355.9 | 0.1 | 0.6 / 0.7 |
| minicpm5-15b-a2.5b | 34 | 362.5 / 366.3 | 0.0 | 0.2 |
| muse-glimmer-1.5-30b | — | — | — | 0.9 / 3.5 |
| nanbeige4.3-3b | 21 | 242.4 / 242.5 | 0.1 | 0.7 / 0.6 |
| mistral-5-nano-95b-a7b | — | — | — | 0.3 / 0.4 |

#### External benchmarks

Scores are shared across both profiles. Muse Glimmer and Mistral Nano have no thinking-off results because their configured templates don't offer a native off setting.

| Model | IFEval | GSM8K | HumanEval |
|---|---|---|---|
| qwen3.8-27b | 85 | 95 | 100 |
| ornith-1.5-35b-a3b | 70 | 85 | 100 |
| gemma-4-26b-a4b | 90 | 90 | 100 |
| tiel-coder-35b-a3b | 70 | 95 | 100 |
| inkling-2-mini | 80 | 90 | 100 |
| qwen4-35b-a3b | 85 | 90 | 95 |
| nemotron-labs-cascade-3-30b-a3b | 60 | 85 | 100 |
| minicpm5-15b-a2.5b | 80 | 95 | 95 |
| muse-glimmer-1.5-30b | — | — | — |
| nanbeige4.3-3b | 50 | 90 | 95 |
| mistral-5-nano-95b-a7b | — | — | — |

## Machine

The Windows and Linux runs were measured on this dual-boot PC:

- Windows 11 26H2 (build 10.0.26300) for the Windows runs
- Ubuntu 25.10, kernel 6.17, NVIDIA driver 595.71 for the Linux runs
- Intel Core Ultra 9 285K, 24 cores
- 32 GB Corsair DDR5-4800 (2×16 GB)
- NVIDIA GeForce RTX 5090, 32 GB VRAM
- llama-server for every candidate; on Windows the qwen3.8 judge stays on Ollama 0.40.16, on Linux it runs on llama-server
- Context 16384, 12 threads, one model loaded at a time

## Reading the report

qwen3.8-27b is the baseline column. "vs baseline" is a speed ratio against it. Lower turn time is faster.

**Speed**

- **TTFT** is milliseconds to the first token, thinking off.
- **tok/s** is decode speed on a fixed 512-token generation, thinking off. Thinking does not change this rate.
- **Turn no-think** and **turn think** (called **turn medium** in older reports) are seconds to finish a short code edit, from send until the model stops. A `*` on a turn time means at least one of the 3 runs hit the 8192-token cap and was left out of the mean.

**Quality**

Scores are 0–100. Local tasks are the best of 3 runs with thinking on at the run's configured effort. A row is missing when that run did not score it.

| Mark | Where | Meaning |
|---|---|---|
| none | quality cell | Deterministic. Pass rate of exact checks, or of a hidden unit test that actually runs. |
| `*` | quality cell | LLM-judged by qwen3.8 on a 0/1/2 rubric, scaled to 0–100. The judge also scores its own baseline answers. |
| `*` | turn time | A run hit the token cap. Different from the quality star. |
| `†` | ifeval, gsm8k, humaneval | Percent correct on 20 samples, thinking off, one try each. A thinking trace is graded as a wrong answer. |
| `!` | any timed trial | Paging VRAM: after the first 3 seconds, most busy seconds were under 40% GPU and over 4 GB/s on the bus. Treat that number as a model that did not fit. |
| `—` | any cell | Not run, or the turn never finished under the cap. |

**Notes** name the best candidate on each task. The baseline is left out of that list, so a row of 100s still names every candidate when qwen also scored 100. The recommendation paragraph and the minimax note are fixed prose and can lag the tables. Read the tables.

**VRAM**, when present, lists each model and trial that was paging. A trial of only a couple of seconds is too short to judge.

## Tasks

| Task | What a high score means |
|---|---|
| `json_extract` | Invoice JSON: vendor Bluepeak, due 2027-03-31, amount 4132.50 |
| `constraints` | Exactly 4 short sentences, facts split, banned words absent |
| `math_word` | Answer line is 32 minutes |
| `coding` | `fold_ledger` passes 5 hidden cases (voids, comments, currency) |
| `reasoning` | The unique seating is Dev in the middle |
| `fix_it` | The fix handles a 3rd occurrence, not just a cleanup |
| `summarize` | Two sentences: keeps 34%, 9%, three corridors; drops the rejected curfew and the pre-existing 2% |
| `rewrite_tone` | Keeps the order facts, drops the sarcastic $50 and the bike courier, polite tone |
| `triage` | Picks the passage-supported answer and does not adopt the invented one |
| `ifeval` | Follows a concrete format instruction |
| `gsm8k` | Short grade-school word problem |
| `humaneval` | Small Python function passes its unit tests |
| `mbpp` (opt-in) | [Mostly Basic Python Problems](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/mbpp): a short Python program passes its assertions (sanitized split, one response per problem) |

## Run

Start the Ollama app (or run `ollama serve` in a separate terminal) so the configured judge is reachable. `e2e.py` starts the candidate llama-server processes itself.

```
uv run e2e.py
```

The Windows end-to-end run evaluates the `low` and `high` profiles, then scores the three rubric tasks with the qwen3.8 judge for each profile. IFEval, GSM8K, and HumanEval run once with thinking off (20 samples each), and their scores go into both results files. The outputs are `results-low.json`, `results-high.json`, `REPORT-low.md`, and `REPORT-high.md`. The previous `results.json` and `REPORT.md` are left untouched. Re-runs skip finished downloads.

Every candidate is served by llama-server. The qwen3.8 baseline uses the GGUF blob already in Ollama's store, and the judge stays on Ollama.

The Windows config, which the Linux runner uses to generate its own config, includes Qwen4-35B-A3B and the new [model candidates](MODEL-CANDIDATES.md): Nemotron Cascade-3, MiniCPM5, Muse Glimmer 1.5, Nanbeige4.3, and Mistral 5 Nano Preview (95B total, about 7B active). Mistral uses the 26.76 GB IQ2_XXS GGUF; treat it as an extreme-quantization result and check for offload at 16K. The five downloads total about 79 GB. End-to-end runs use llama-server b13604 or newer and download a compatible build if needed. Muse Glimmer and Mistral omit thinking-off speed and external scores because their configured templates don't offer a native off setting. They still run thinking-on local tasks and edit latency.

### Download weights without benchmarking

```bash
uv run e2e.py --download-only
```

This reuses existing weights, downloads missing GGUFs to the Hugging Face cache, and updates `config.yaml` with their paths. It does not install llama-server, start servers, or write benchmark results. Ollama does not need to be running with the default config.

### Compare low and high reasoning effort

`e2e.py` runs both profiles automatically. For just the local eval, without the judge or external benchmarks, use the same executable for both runs (Git Bash):

```bash
LLAMA=.bin/b13604/llama-server.exe  # Substitute your installed b13604-or-newer binary.
for effort in low high; do
  uv run --with requests --with pyyaml run_eval.py --llama "$LLAMA" \
    --effort-profile "$effort" --no-judge --out "results-$effort.json" || break
done
```

The high profile requests `xhigh` on Qwen3.8, whose template has no `high`. The output records the requested effort for each model. Ornith and Gemma's Windows GGUF templates support thinking on/off but don't expose graded effort, so low and high aren't distinct settings for them. The thinking-off speed tests are unchanged; the external benchmarks are not part of this comparison. With Ollama running, score each file separately with `run_eval.py --judge-only --out results-low.json` (and likewise for `results-high.json`).

### Optional coding benchmark: MBPP

After the Windows end-to-end run, add MBPP to the external results with Docker running:

```bash
uv run external_evals.py --mbpp --sandbox docker --out results-low.json --out results-high.json
uv run report.py --results results-low.json --out REPORT-low.md
uv run report.py --results results-high.json --out REPORT-high.md
```

This also reruns the default three external tests. MBPP scores one completion per problem against assertions in Docker; it uses the same 20-item limit as the other external tests. It adds a second short Python benchmark, not a repository-level coding test.

## Linux

Boot the Linux install and run this from the same checkout:

```
uv run e2e-linux.py
```

The Linux runner benchmarks the models in `config.yaml` using the same GGUFs as Windows, including Inkling. It mounts unmounted Windows disks read-only through `udisksctl` and never downloads weights. The judge uses Ollama if the configured model is present; otherwise it serves the qwen GGUF with llama-server.

The script writes `results-linux-{low,high}.json`, `REPORT-linux-{low,high}.md`, and `external_logs_linux/`, leaving the Windows outputs untouched. See [README.linux.md](README.linux.md) for setup.
