# Eval guide

[Executive summary](README.md) · [Context-grid data and plots](CONTEXT-GRID.md) · [Models and quantizations](MODEL-CANDIDATES.md)

## Machine and runners

Both boots run on an Intel Core Ultra 9 285K, 32 GB DDR5-4800, and an NVIDIA RTX 5090 with 32 GB VRAM. Windows is Windows 11 26H2 (build 10.0.26300); Linux is Ubuntu 25.10 (kernel 6.17, NVIDIA driver 595.71). Local and external evals use a 16,384-token context and 12 CPU threads, with one candidate model loaded at a time.

Candidates use llama-server. The latest Windows run used llama.cpp b13638, and the Windows grid also tested four installed tags in Ollama 0.40.25. The Windows rubric judge is qwen3.8 on Ollama; the recorded Linux run used llama-server for both candidates and judge. Linux started generating sooner for all nine models with comparable thinking-off TTFT, but decode speed was mixed. The historical Linux context grid used b13649; the comparison does not isolate an OS effect.

The baseline uses the Qwen3.8 GGUF blob in Ollama's store. Inkling 2 Mini uses ggml-org's `Inkling-2-Mini-IQ4_NL.gguf`, with NVFP4 experts in layers 0–19 at 4-bit and the other matrices at Q8_0. Mistral Nano uses the 26.76 GB `IQ2_XXS` GGUF; treat that as an extreme-quantization result. See the [candidate notes](MODEL-CANDIDATES.md) for additional model and template details.

## Reading the reports

| Measure or mark | Meaning |
|---|---|
| TTFT | Milliseconds to the first nonempty streamed delta, including reasoning. Thinking is off unless marked `low`. |
| Decode speed | Estimated tokens/s from nonempty streamed deltas (including reasoning) with a 512-token cap, using the same mode as TTFT. “vs baseline” uses Qwen3.8-27B. |
| Edit turn | Time from request to completion of a short edit. A `*` means at least one of the three runs hit the 8,192-token limit and was omitted from the mean. `0.0` is rounded. |
| Local score | Best of three thinking-on attempts at the profile's effort. Six tasks use deterministic checks; three use a qwen3.8 rubric (0/1/2 scaled to 0–100). The judge also scores the baseline's answers. A quality `*` marks a judged score. |
| `†` / `‡` | External scores: `†` is thinking off; `‡ (low)` uses measured low effort where off is unsupported. Both Windows comparison matrices use this fallback. The profile-specific table shows the actual requested effort. Each benchmark uses 20 samples; IFEval uses strict prompt-level accuracy. |
| `!` | The GPU monitor flagged possible paging: after the first three seconds, most busy samples had under 40% GPU utilization and over 4 GB/s on the bus. Short trials may be inconclusive. The context grid has separate memory measurements. |
| `—` | No score or timing: not run, unsupported mode, or no completion within the cap. A skipped grid cell is blank, not a measured failure. |

On December 26, 2026, the two missing Windows speed probes were run with `low` (three trials per model after warmup, 16K context). Both profiles show the same means. The edit comparison reuses each model’s original low-effort edit; these are not thinking-off measurements. TTFT is not necessarily time to the first visible answer word.

Qwen3.8 maps the `high` profile to `xhigh`. The configured Ornith and Gemma templates expose thinking on/off but don't necessarily distinguish graded efforts. Glimmer and Mistral Nano have no native thinking-off mode in these configurations; they still get local and external thinking-on results. External requests have a 2,048-token output budget, so a thinking trace can crowd out a scored answer. The current Windows reports include all four external benchmarks; the historical Linux reports only contain the earlier thinking-off IFEval, GSM8K, and HumanEval pass.

The VRAM section counts recorded monitor summaries for the 16K suite, including thinking-on external tests when available. The [long-context measurements](CONTEXT-GRID.md#windows-results) are separate. The Windows workflow refreshes the README tables from both profiles; to refresh them without benchmarking, add `--update-readme` when rendering `results-high.json` with `report.py`. See [older Windows](REPORT.md) and [older Linux](REPORT-linux.md) reports for historical runs.

## Tasks

| Task | What the benchmark checks |
|---|---|
| `json_extract` | Invoice JSON: vendor Bluepeak, due 2027-03-31, amount 4132.50. |
| `constraints` | Exactly four short sentences, facts split as requested, banned words absent. |
| `math_word` | Answer line is 32 minutes. |
| `coding` | `fold_ledger` passes five hidden cases (voids, comments, currency). |
| `reasoning` | The unique seating puts Dev in the middle. |
| `fix_it` | The fix handles a third occurrence, not just a cleanup. |
| `summarize` | Keeps 34%, 9%, and three corridors; drops the rejected curfew and the pre-existing 2%. |
| `rewrite_tone` | Keeps the order facts, drops the sarcastic $50 and the bike courier, and is polite. |
| `triage` | Picks the passage-supported answer, not the invented one. |
| IFEval | Follows concrete format instructions; scored at the strict prompt level. |
| GSM8K | Solves grade-school word problems. |
| HumanEval | Implements a Python function from its signature and docstring and passes withheld tests. |
| MBPP | Solves small Python exercises from English descriptions and supplied assertions (sanitized split, one response per problem). |

## Agent tests

These are small, deterministic smoke tests for local coding agents, not a substitute for SWE-bench or a real repository trial. The suite uses llama-server with a 40,960-token context, requests `low` once per model, and reuses the result in both reports. It does **not** run Pi or give the candidate access to your shell. We request greedy decoding, up to 2,048 output tokens per response, and at most 12 assistant turns and 18 tool calls per interactive task.

| Test | Pass condition |
|---|---|
| Tool chain | Use native function calls in three successive turns to look up a build, its manifest and the owning team, passing the returned identifiers forward. Return the exact team name. A guessed answer alone fails. |
| Repository | Inspect and edit both affected modules in a three-file Python project. Keep the entry point fixed, run the public regression test, and pass private cases for parsing, rendering, and composition. |
| Recovery | Observe the original failing billing test, infer the missing pricing rule from the failure, edit the implementation, rerun successfully, and pass hidden boundary cases. |
| Code 4K / 32K | Implement a Python function using three rules at roughly 10%, 50%, and 90% of a synthetic reference manual. Only distractor count changes. Check six inputs including negative and large integers. The server tokenizer sizes each prompt and reported input counts are recorded. |

Each cell is one attempt, not an estimated success rate. Timing excludes server startup but includes tokenization, model calls, tools, and Docker checks. Fast failures are not speed wins. `agents_low` in each profile JSON records the verdict, elapsed seconds, and tool summaries or prompt length. A model failure is a result; a Docker or server error interrupts the stage rather than silently counting as a wrong answer.

Generated Python runs in disposable Linux containers using `python:3.12-bookworm`, without networking or host mounts, as a non-root user with a read-only root filesystem, a temporary working directory and resource limits. The host compares actual outputs against expected values. The test tools accept only the fixture’s file names. Cache keys include the resolved image ID, model, runtime, and agent code.

To run only these tests from Git Bash, with Docker running and weights already present:

```bash
uv run agent_eval.py --llama .bin/b13638/llama-server.exe \
  --models ornith-1.5-35b-a3b qwen4-35b-a3b qwen3.8-27b --out agent-results.json
```

Substitute your installed executable. On Linux, add `--config config-linux.yaml`. Omit `--models` for all configured candidates, or add `--force` to bypass the agent cache. The standalone command writes a separate JSON file; the full workflow also refreshes reports.

## Run the full suite

### Windows

1. Start Ollama so the qwen3.8 judge is reachable.
2. Start Docker Desktop with the WSL 2 backend in Linux-container mode. From a **native Windows terminal** (Git Bash is fine), check that `docker info --format '{{.OSType}}'` prints `linux` and `docker compose version` succeeds. Docker runs the generated Python for HumanEval and MBPP; it doesn't need GPU access.
3. Run `uv run e2e.py` from this directory. The harness resolves GGUF paths, selects or downloads llama-server b13604 or newer, runs the benchmarks, and regenerates the reports and plots. To cache weights without starting models or requiring Docker, use `uv run e2e.py --download-only`.

### Linux

Run `uv run e2e-linux.py` from the same checkout. See [Linux setup](README.linux.md) for Docker Engine, CUDA, cached model paths, read-only NTFS mounting, and `--prepare-only` or `--serve`.

### Resume or add a model

Add a candidate to `config.yaml` and rerun. `.eval-cache/` stores separate per-model, per-phase results for each OS. Changes to benchmark code, relevant settings, the GGUF path/size/mtime, or detected runtime can invalidate the affected entries. Use `--force` to make fresh measurements, including after an environment change the cache doesn't detect. Historical reports are not cache seeds.

Both entry points require HumanEval and MBPP and fail early if Docker or Compose is unavailable. If a coding benchmark cannot complete, the error points to the Inspect logs. The full grid tries each configured GGUF on llama-server. Windows also grids matching **already installed** Ollama tags; it doesn't import extra model copies.

| Output | Location |
|---|---|
| Windows reports and scores | `REPORT-{low,high}.md`, `results-{low,high}.json` |
| Linux reports and scores | `REPORT-linux-{low,high}.md`, `results-linux-{low,high}.json` |
| New grid CSVs, raw runs, and plots | `context-grid-runs/<os>/<backend>/` |
| Published grid snapshots | [`context-grid-results/`](context-grid-results/) |
| External benchmark logs | `external_logs/e2e-<os>/` |

## Standalone commands

**Local tasks only**, using the same installed executable for both profiles (Git Bash):

```bash
LLAMA=.bin/b13638/llama-server.exe  # Substitute your installed build.
for effort in low high; do
  uv run --with requests --with pyyaml run_eval.py --llama "$LLAMA" \
    --effort-profile "$effort" --no-judge --out "local-$effort.json" || break
done
```

To score the rubric tasks later, start the configured judge and run `uv run --with requests --with pyyaml run_eval.py --judge-only --out local-low.json` (and likewise for `local-high.json`).

**Glimmer external evals only**, with thinking on at `low` and Docker for the coding tasks:

```bash
printf '[{"name":"muse-glimmer-1.5-30b"}]\n' > glimmer-external-rerun.json
uv run external_evals.py --models muse-glimmer-1.5-30b --reasoning-effort low \
  --mbpp --sandbox docker --out glimmer-external-rerun.json --logs external_logs/glimmer-windows-rerun
```

The earlier [standalone Glimmer run](results-windows-glimmer-low.json) used the local HumanEval sandbox and did not run MBPP. Use the low/high reports for the full-suite Glimmer scores.

**Thinking-off external pass** (including MBPP), writing into copies of the Windows profile files:

```bash
cp results-low.json external-low.json
cp results-high.json external-high.json
uv run external_evals.py --mbpp --sandbox docker --out external-low.json --out external-high.json
uv run report.py --results external-low.json --out EXTERNAL-low.md
```

For **grid-only runs or plot regeneration**, see the [context-grid commands](CONTEXT-GRID.md#regenerating-the-plots).
