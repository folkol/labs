# Local model eval

Speed and quality of local models against a qwen3.8-27b baseline.

## Findings

Latest Windows run: **2026-12-23 to 2026-12-25**, 11 models served by llama.cpp **b13638** on an RTX 5090. Full results: [low profile](REPORT-low.md) and [high profile](REPORT-high.md), including Docker-scored HumanEval and MBPP. [REPORT.md](REPORT.md) is the older 2026-11-22 run.

- **MiniCPM5 decoded fastest** at 375.5–385.4 tok/s (4.48–4.60× the baseline), passed all six deterministic local tasks in both profiles, and led thinking-off IFEval at 95. **Nemotron** was second fastest at 330.8–335.4 tok/s. **Nanbeige** had the lowest TTFT (39–41 ms).
- **Inkling** matched the thinking-off baseline on GSM8K, HumanEval, and MBPP (95 / 100 / 95), missing one more IFEval prompt (85 vs. 90). **Gemma** was the only model to score 100 on both thinking-off coding benchmarks.
- **Thinking on did not consistently improve these scores** with a 2,048-token output budget and 20 samples per benchmark. Low-effort Qwen4 reached 100 on GSM8K; high-effort Ornith reached 100 on both coding benchmarks. See each profile for the full results.
- **Muse Glimmer and Mistral Nano** passed all six deterministic local tasks in both profiles and are scored in the thinking-on external pass. Their templates don't offer a native thinking-off mode, so the thinking-off columns are blank.

### Speed

Paired values are **low / high**; a single value applies to both. The baseline uses `xhigh` for the high profile. TTFT and decode are measured with thinking off, so differences between profiles in those columns are not effects of reasoning effort.

| Model | TTFT (ms) | Decode (tok/s) | Edit, thinking off (s) | Edit, thinking on (s) |
|---|---|---|---|---|
| qwen3.8-27b | 162 / 154 | 83.7 / 83.9 | 0.3 | 0.7 / 1.2 |
| ornith-1.5-35b-a3b | 85 / 93 | 325.5 / 326.1 | 0.1 | 0.2 |
| gemma-4-26b-a4b | 113 / 121 | 227.8 / 226.3 | 0.1 | 0.7 |
| tiel-coder-35b-a3b | 82 / 86 | 284.9 / 280.2 | 0.1 | 0.2 |
| inkling-2-mini | 160 | 177.0 / 175.3 | 0.4 | 0.4 / 0.6 |
| qwen4-35b-a3b | 147 / 145 | 197.1 / 193.6 | 0.2 | 0.2 |
| nemotron-labs-cascade-3-30b-a3b | 155 / 613 | 335.4 / 330.8 | 0.1 | 1.5 / 0.4 |
| minicpm5-15b-a2.5b | 57 / 67 | 385.4 / 375.5 | 0.0 | 0.1 |
| muse-glimmer-1.5-30b | — | — | — | 0.9 / 2.0 |
| nanbeige4.3-3b | 41 / 39 | 247.2 / 243.0 | 0.1 | 0.6 |
| mistral-5-nano-95b-a7b | — | — | — | 0.4 |

### External benchmarks

These **thinking-off** scores are shared across both reports: 20 samples per benchmark, so one sample is worth five points. IFEval uses the strict prompt score. The full thinking-on tables are in the [low](REPORT-low.md#external-benchmarks-with-thinking-on) and [high](REPORT-high.md#external-benchmarks-with-thinking-on) reports.

| Model | IFEval | GSM8K | HumanEval | MBPP |
|---|---:|---:|---:|---:|
| qwen3.8-27b | 90 | 95 | 100 | 95 |
| ornith-1.5-35b-a3b | 80 | 90 | 100 | 95 |
| gemma-4-26b-a4b | 85 | 90 | 100 | 100 |
| tiel-coder-35b-a3b | 80 | 85 | 95 | 95 |
| inkling-2-mini | 85 | 95 | 100 | 95 |
| qwen4-35b-a3b | 80 | 95 | 90 | 95 |
| nemotron-labs-cascade-3-30b-a3b | 60 | 85 | 95 | 85 |
| minicpm5-15b-a2.5b | 95 | 85 | 100 | 95 |
| muse-glimmer-1.5-30b | — | — | — | — |
| nanbeige4.3-3b | 45 | 90 | 95 | 65 |
| mistral-5-nano-95b-a7b | — | — | — | — |

#### Glimmer thinking-on (Windows)

| Reasoning effort | IFEval (strict) | GSM8K | HumanEval | MBPP |
|---|---:|---:|---:|---:|
| `low` | 95 | 95 | 100 | 95 |
| `high` | 60 | 90 | 95 | 95 |

These are the full-suite scores for the official INT4 `Q4_K` GGUF, not thinking-off scores. The earlier [standalone Glimmer run](results-windows-glimmer-low.json) is retained separately; it used the local HumanEval sandbox and did not run MBPP.

Inkling 2 Mini is a 26B looped mixture-of-experts model (about 3B active per token) from Thinking Machines Lab, released 2026-11-20. The weights are `thinkingmachines/Inkling-2-Mini`. This eval runs ggml-org's `Inkling-2-Mini-IQ4_NL.gguf`: Pedro Cuenca's conversion, with the NVFP4 experts in layers 0–19 at 4-bit and the other matrices at Q8_0.

### Windows context grid

The Windows run measured 11 GGUFs with llama-server and four installed Ollama models. See the [Windows grid results](CONTEXT-GRID.md#windows-results) for the CSV files, heatmaps, and the large-allocation slowdown. The Nanbeige grid was stopped early; its 44 unmeasured cells are blank.

### Linux, same PC

Latest Linux run: **2026-12-23**, on Ubuntu 25.10 with the same 11 models as Windows and llama-server for both candidates and judge. Full local task scores and VRAM observations: [low profile](REPORT-linux-low.md) and [high profile](REPORT-linux-high.md). See also the [older 2026-11-22 report](REPORT-linux.md).

- **MiniCPM5 decoded fastest** at 362.5–366.3 tok/s (4.44–4.52× the Linux baseline), completed the thinking-on edit in 0.2 s, and passed all six deterministic local tasks in both profiles. **Nemotron** was second fastest at 349.1–355.9 tok/s. **Nanbeige** had the lowest TTFT at 21 ms.
- **Gemma led IFEval** at 90 versus the baseline's 85 and tied it on HumanEval, but scored 12 on local constraints and 50 / 0 on local coding. **Tiel-Coder and MiniCPM5** matched the baseline's 95 on GSM8K; Tiel-Coder also matched its 100 on HumanEval.
- **TTFT was lower on Linux for all nine models with thinking-off measurements**, but decode speed was mixed. For example, MiniCPM5 started in 34 ms versus 57 / 67 ms on Windows, but decoded more slowly. Each external benchmark used only 20 samples, and the rubric judge used a different backend, so these runs don't isolate the OS's effect on quality.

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
- llama-server for every candidate in the local and external evals; the qwen3.8 judge runs on Ollama on Windows and llama-server on Linux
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
| `mbpp` (requires Docker) | [Mostly Basic Python Problems](https://github.com/UKGovernmentBEIS/inspect_evals/tree/main/src/inspect_evals/mbpp): a short Python program passes its assertions (sanitized split, one response per problem) |

## Run

Start the Ollama app (or run `ollama serve` in a separate terminal) so the configured judge is reachable. Start Docker Desktop with the WSL 2 backend in Linux-container mode. From a native Windows shell, check `docker info --format '{{.OSType}}'` (it should print `linux`) and `docker compose version`. Docker doesn't need GPU access; `e2e.py` starts the GPU-backed candidate llama-server processes on the host.

```
uv run e2e.py
```

One run evaluates the local `low` and `high` profiles, scores the rubric tasks, runs IFEval, GSM8K, and HumanEval (20 samples each), and benchmarks the context grid. Thinking-off external scores are shared by both profiles; each profile also gets its own thinking-on external scores. Models without a native thinking-off mode still get thinking-on scores. The full suite requires both HumanEval and MBPP and runs both in Docker. E2E fails before preparing models if Docker or Compose is unavailable, and fails with the Inspect log directory if either coding benchmark cannot complete.

Add a candidate to `config.yaml` and use the same command again. The first run populates `.eval-cache/windows/`; older reports are not used as cache entries. Future runs reuse matching per-model benchmark results and always rebuild `results-{low,high}.json`, `REPORT-{low,high}.md`, and the plots. Changes to benchmark code, relevant settings, the GGUF path/size/mtime, or the detected runtime invalidate the affected entries. Use `uv run e2e.py --force` to remeasure everything, including after an environment change that the cache does not detect.

The full 16K–256K grid runs for each configured GGUF with llama-server and, on Windows, for models with already-installed matching Ollama tags. It doesn't import extra Ollama copies automatically. Current CSVs, raw runs, and plots are under `context-grid-runs/windows/{llama,ollama}/`. The historical standalone grid and `results.json` / `REPORT.md` are untouched.

Every candidate is served by llama-server. The qwen3.8 baseline uses the GGUF blob already in Ollama's store, and the judge stays on Ollama.

The Windows config, which the Linux runner uses to generate its own config, includes Qwen4-35B-A3B and the new [model candidates](MODEL-CANDIDATES.md): Nemotron Cascade-3, MiniCPM5, Muse Glimmer 1.5, Nanbeige4.3, and Mistral 5 Nano Preview (95B total, about 7B active). Mistral uses the 26.76 GB IQ2_XXS GGUF; treat it as an extreme-quantization result and check for offload at 16K. The five downloads total about 79 GB. End-to-end runs use llama-server b13604 or newer and download a compatible build if needed. Muse Glimmer and Mistral omit thinking-off speed and external scores because their configured templates don't offer a native off setting. They still run thinking-on local tasks and edit latency. Glimmer also has a [separate Windows thinking-on external run](#glimmer-thinking-on-windows).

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

### Run Glimmer's external benchmarks with thinking on (Windows)

The full workflow now includes this pass. To rerun only Glimmer at `low` effort and keep it separate from the thinking-off results, use Git Bash with native Windows Python:

```bash
printf '[{"name":"muse-glimmer-1.5-30b"}]\n' > glimmer-external-rerun.json
uv run external_evals.py --models muse-glimmer-1.5-30b --reasoning-effort low --limit 20 --out glimmer-external-rerun.json --logs external_logs/glimmer-windows-rerun
```

This runs IFEval, GSM8K, and HumanEval. HumanEval executes generated Python in the local sandbox by default; add `--sandbox docker` if you have Docker and want isolation.

### Run MBPP outside the full suite

The end-to-end workflow requires MBPP. To run just the standalone thinking-off external pass with MBPP:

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
