# Local model eval

Speed and quality of local models against a qwen3.8-27b baseline.

## Findings

Latest Windows run: **2026-12-08**, six models served by llama-server on an RTX 5090. Paired values are **low / high** profile results; qwen3.8 uses `xhigh` for the high profile. Single values apply to both profiles. [REPORT.md](REPORT.md) is the older 2026-11-22 run.

| Metric | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b |
|---|---|---|---|---|---|---|
| TTFT (ms) | 161 / 153 | 79 / 88 | 177 / 120 | 92 / 77 | 132 / 127 | 166 / 152 |
| Decode (tok/s) | 79.0 / 80.1 | 291.6 / 299.6 | 201.8 / 203.7 | 259.9 / 260.4 | 144.3 / 144.2 | 186.4 / 186.5 |
| Turn, thinking off (s) | 0.3 | 0.1 | 0.2 / 0.1 | 0.1 | 0.5 | 0.2 |
| Turn, thinking on (s) | 0.7 / 1.3 | 0.2 | 0.8 | 0.2 | 0.5 / 0.8 | 0.3 |
| json_extract, math_word, reasoning, fix_it | 100 | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 0 | 100 | 100 | 100 |
| coding | 100 | 100 | 0 / 50 | 100 | 100 | 100 |
| summarize | 67* / 83* | 67* | 83* / 100* | 67* | 67* / 83* | 83* |
| rewrite_tone | 67* | 100* | 67* | 100* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 85† | 85† | 90† | 90† | 85† | 80† |
| gsm8k | 95† | 85† | 90† | 95† | 90† | 95† |
| humaneval | 100† | 100† | 100† | 100† | 95† | 90† |

TTFT and decode are measured with thinking off; differences between profiles in those rows are not effects of reasoning effort. A star marks a qwen3.8 rubric score. External benchmarks (†) used the same 20 thinking-off samples per benchmark for both profiles; one sample is worth five points. IFEval uses the strict prompt score.

- **Ornith decoded fastest** at 292–300 tok/s (about 3.7× the baseline). It passed every exact-check task, but scored 85 on GSM8K versus the baseline's 95.
- **Tiel-Coder matched or beat the baseline on all three external benchmarks** (90/95/100 vs 85/95/100), decoded at about 260 tok/s, and tied Ornith's 0.2 s thinking-on edit time in both profiles.
- **Gemma led high-profile summarization** (100), but scored 0 on constraints and 0/50 on coding. **Qwen4** passed every exact check and tied the baseline on GSM8K, but scored 90 on HumanEval. **Inkling** passed every exact check and decoded at about 144 tok/s; its thinking-off edit still took 0.5 s versus the baseline's 0.3 s.

Inkling 2 Mini is a 26B looped mixture-of-experts model (about 3B active per token) from Thinking Machines Lab, released 2026-11-20. The weights are `thinkingmachines/Inkling-2-Mini`. This eval runs ggml-org's `Inkling-2-Mini-IQ4_NL.gguf`: Pedro Cuenca's conversion, with the NVFP4 experts in layers 0–19 at 4-bit and the other matrices at Q8_0.

### Linux, same PC

Latest Linux run: **2026-12-08**, on Ubuntu 25.10 with the same six GGUFs as Windows and llama-server for both candidates and judge. The table uses the same **low / high** convention as above. See the [low report](REPORT-linux-low.md), [high report](REPORT-linux-high.md), and [older 2026-11-22 report](REPORT-linux.md).

| Metric | qwen3.8-27b | ornith-1.5-35b-a3b | gemma-4-26b-a4b | tiel-coder-35b-a3b | inkling-2-mini | qwen4-35b-a3b |
|---|---|---|---|---|---|---|
| TTFT (ms) | 99 | 47 | 116 / 64 | 49 / 50 | 68 | 81 / 85 |
| Decode (tok/s) | 81.7 / 81.2 | 303.7 / 318.4 | 207.3 / 210.7 | 276.1 / 275.8 | 150.3 / 150.4 | 194.6 / 196.8 |
| Turn, thinking off (s) | 0.2 | 0.1 | 0.1 | 0.1 | 0.4 / 0.5 | 0.1 |
| Turn, thinking on (s) | 0.6 / 1.1 | 0.2 | 0.7 / 0.6 | 0.2 | 0.4 / 0.6 | 0.2 |
| json_extract, math_word, reasoning, fix_it | 100 | 100 | 100 | 100 | 100 | 100 |
| constraints | 100 | 100 | 0 | 100 | 100 | 100 / 88 |
| coding | 100 | 100 | 100 / 0 | 100 | 100 | 100 |
| summarize | 67* / 83* | 83* / 67* | 83* | 67* / 83* | 83* | 83* |
| rewrite_tone | 67* / 50* | 100* | 67* | 100* | 100* | 100* |
| triage | 100* | 100* | 100* | 100* | 100* | 100* |
| ifeval | 85† | 80† | 90† | 95† | 90† | 75† |
| gsm8k | 95† | 85† | 90† | 95† | 90† | 95† |
| humaneval | 100† | 100† | 100† | 100† | 95† | 90† |

- **Ornith decoded fastest** at 304–318 tok/s (3.7–3.9× the Linux baseline) and passed every exact check in both profiles. **Tiel-Coder** decoded at about 276 tok/s, passed every exact check, and beat the baseline on IFEval (95 vs 85) while matching it on GSM8K and HumanEval.
- **Every model started generating sooner and decoded faster** in both Linux profiles than in the corresponding December Windows profiles. For example, Ornith's TTFT was 47 ms on Linux versus 79–88 ms on Windows. The external benchmarks used only 20 samples each and the rubric judge used a different backend, so quality differences are not evidence of an OS effect.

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

## Run

```
uv run e2e.py
```

The speed and local tasks run once per effort profile (`low` and `high`), then the qwen3.8 judge scores the rubric tasks for each. IFEval, GSM8K, and HumanEval run once (20 samples each, thinking off) and feed both profiles.

Every candidate uses llama-server; the judge stays on Ollama. The run writes `results-low.json`, `results-high.json`, `REPORT-low.md`, and `REPORT-high.md`.

## Linux

Boot the Linux install and run this from the same checkout:

```
uv run e2e-linux.py
```

All six candidates use the same GGUFs as Windows, read in place from the Windows disks. The script mounts those disks read-only through `udisksctl` and never downloads weights. The judge uses Ollama if the configured model is present, otherwise it serves the qwen GGUF with llama-server.

The script writes `results-linux-{low,high}.json`, `REPORT-linux-{low,high}.md`, and `external_logs_linux/`, leaving the Windows outputs untouched. See [README.linux.md](README.linux.md) for setup.
