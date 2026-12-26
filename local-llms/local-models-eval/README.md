# Local model eval

Speed, quality, and context limits for 11 local models against a Qwen3.8-27B baseline on an RTX 5090 (32 GB). Latest runs: **Windows, Dec 23–25, 2026** · **Linux, Dec 23, 2026**.

## Local setup

### Run Pi with Glimmer on Windows

Install [Pi](https://pi.dev/) and a CUDA build of [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) with router support (`b13638` tested). Put `llama-server.exe` on `PATH` or use the benchmark copy in `.bin/b13638/`. The [Glimmer preset](glimmer.ini) runs offline, so if the weights aren’t already in your Hugging Face cache, download them once with [uv](https://docs.astral.sh/uv/):

```bash
uvx hf download meta-models/Muse-Glimmer-1.5-30B-GGUF Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
```

Double-click [`serve-glimmer.bat`](serve-glimmer.bat) and leave it running. It loads Glimmer locally with a **256K** context window on the tested 32 GB GPU. For a smaller window, run `set CTX=65536` in Command Prompt before launching the batch file, or use `make serve-glimmer` (64K by default). In another terminal, run `pi` in the project you want to work on. Use `/login llama.cpp` once, accept `http://127.0.0.1:9931` and leave the API key blank. Then select `glimmer` with `/model` and set thinking to `low`. Pi runs the tools; llama-server runs inference. Neither Docker nor Ollama is needed for this setup.

### Run the test suites

**Model benchmarks:** Stop the Pi server first to free GPU memory. Install `uv` and start Docker with Linux containers and Compose. On Windows, use native Python (Git Bash is fine), start Ollama and make sure the judge is available with `ollama pull qwen3.8`. From this directory, run the command for your OS:

```bash
uv run e2e.py        # Windows
uv run e2e-linux.py  # Linux
```

The [full suite](EVAL-GUIDE.md#run-the-full-suite) resolves model weights, runs speed, quality, coding, agent and context tests, then regenerates reports and plots. Rerun to reuse unchanged results, or append `--force` to remeasure. The separate [Assisted Coding Eval](ASSISTED-EVAL.md) requires the private task pack; with it, run `uv run assisted_eval.py calibrate`, then `uv run assisted_eval.py run` and `uv run assisted_eval.py report`.

**Harness checks:** To test the evaluation code without loading any models, run both commands:

```bash
uv run --with requests --with pyyaml python -m unittest test_agent_eval test_assisted_eval test_context_grid test_e2e test_e2e_linux test_model_candidates test_report test_run_eval
uv run --with requests --with pyyaml python test_tasks.py
```

## Executive summary

- **For repository coding, start with Glimmer or Mistral Nano.** Both finished **20/20** tasks with at most two simulated user corrections. Glimmer solved 16 independently, Nano 14. Inkling finished 19/20. [Assisted coding results](REPORT-assisted.md) use a shell/edit agent, not Pi itself.
- **Ornith remains fast for short turns.** It decoded at about **326 tok/s** on Windows, scored 100 on thinking-off HumanEval and 95 on MBPP, and stayed responsive deep into the context grid. **MiniCPM5** led the separate short-turn speed probe at **376–385 tok/s**.
- **A context allocation can succeed and still be unusably slow.** At the same 64K occupied context, Nanbeige went from **8.1 seconds to 18 minutes** when its configured maximum rose from 144K to 160K. Windows later reported 9.4 GiB of shared GPU memory for llama-server, consistent with the slowdown coming from a spill into system RAM. Nanbeige’s sweep was stopped after 76 cells; the remaining 44 are blank, not failures.
- **Ollama softened Qwen’s Windows cliff, but didn’t eliminate the decode penalty.** At 32K requested occupancy, increasing the maximum from 128K to 256K took Qwen from **5.5 to 355 s** on llama-server, versus **8.5 to 11.2 s** on Ollama. Ollama’s decode rate still fell from **68.7 to 6.1 tok/s**. Ornith’s direct llama-server latency barely moved in the same comparison (**1.5 to 1.6 s**).
- **Thinking off was the better default for these short evals at a fixed budget.** Across nine models tested in both modes, average HumanEval was **97% off, 88% low, and 86% high**. Only **5 of 720** thinking-off answers hit the 2,048-token cap, versus **98** at low and **110** at high. That’s not a verdict against reasoning: retest with more output headroom before generalizing.

**[Agent tests](#agent-tests):** Seven models, including Ornith, Qwen4 and Qwen3.8, passed all five checks. All 11 solved the tool chain and recovered from a failed test. Seven of the eight failures hit the output cap; Nemotron passed the public repository test but exceeded the tool-call budget. These small problems check basic capability, not which model is best at sustained repository work.

**Muse Glimmer:** I’d use `low`. The edit took 0.9 s instead of 2.0 s and no external score improved at `high`. The [separate context grid](context-grid-results/windows/llama/muse-glimmer-1.5-30b-next-turn-grid.png) measured 83.9 tok/s at 32K occupied and 69.5 tok/s at 240K, both at 256K maximum. That grid requested `none`, not a verified `low` setting.

<!-- windows-results -->

## Windows results

Pairs are **low / high**; equal values appear once. Qwen3.8 uses `xhigh` for high. A dash means no measurement, not zero.

### Speed

Mode applies to TTFT, decode (512-token cap) and the comparison edit. Glimmer and Mistral Nano cannot disable thinking, so both profiles use `low` for comparison. TTFT includes reasoning tokens. Edit on shows the requested profile.

| Model | Mode | TTFT (ms) | Decode (tok/s) | Comparison edit (s) | Edit on (s) |
|---|---|---:|---:|---:|---:|
| qwen3.8-27b | off | 162 / 154 | 83.7 / 83.9 | 0.3 | 0.7 / 1.2 |
| ornith-1.5-35b-a3b | off | 85 / 93 | 325.5 / 326.1 | 0.1 | 0.2 |
| gemma-4-26b-a4b | off | 113 / 121 | 227.8 / 226.3 | 0.1 | 0.7 |
| tiel-coder-35b-a3b | off | 82 / 86 | 284.9 / 280.2 | 0.1 | 0.2 |
| inkling-2-mini | off | 160 | 177.0 / 175.3 | 0.4 | 0.4 / 0.6 |
| qwen4-35b-a3b | off | 147 / 145 | 197.1 / 193.6 | 0.2 | 0.2 |
| nemotron-labs-cascade-3-30b-a3b | off | 155 / 613 | 335.4 / 330.8 | 0.1 | 1.5 / 0.4 |
| minicpm5-15b-a2.5b | off | 57 / 67 | 385.4 / 375.5 | 0.0 | 0.1 |
| muse-glimmer-1.5-30b | low | 107 | 86.6 | 0.9 | 0.9 / 2.0 |
| nanbeige4.3-3b | off | 41 / 39 | 247.2 / 243.0 | 0.1 | 0.6 |
| mistral-5-nano-95b-a7b | low | 184 | 189.0 | 0.4 | 0.4 |

### Local quality

Best of three, 0–100. The last three tasks use an LLM judge.

| Model | JSON | Constraints | Math | Coding | Reasoning | Fix | Summary | Tone | Triage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3.8-27b | 100 | 100 | 100 | 100 | 100 | 100 | 83 / 67 | 67 | 100 |
| ornith-1.5-35b-a3b | 100 | 100 | 100 | 100 | 100 | 100 | 83 | 100 | 100 |
| gemma-4-26b-a4b | 100 | 0 / 12 | 100 | 50 / 100 | 100 | 100 | 100 / 83 | 67 | 100 |
| tiel-coder-35b-a3b | 100 | 100 | 100 | 100 | 100 | 100 | 67 / 83 | 100 | 100 |
| inkling-2-mini | 100 | 100 | 100 | 100 | 100 | 100 | 83 | 100 | 100 |
| qwen4-35b-a3b | 100 | 88 | 100 | 100 | 100 | 100 | 83 | 100 | 100 |
| nemotron-labs-cascade-3-30b-a3b | 100 | 100 | 100 | 100 | 100 | 100 | 83 | 100 | 100 |
| minicpm5-15b-a2.5b | 100 | 100 | 100 | 100 | 100 | 100 | 83 | 100 | 100 |
| muse-glimmer-1.5-30b | 100 | 100 | 100 | 100 | 100 | 100 | 83 | 100 | 100 |
| nanbeige4.3-3b | 100 | 100 | 100 | 100 | 100 | 100 | 83 | 100 | 100 |
| mistral-5-nano-95b-a7b | 100 | 100 | 100 | 100 | 100 | 100 | 83 | 83 | 100 |

### External benchmarks

Percent correct, **off / low / high**. For Glimmer and Mistral Nano, only **low / high** are available; use `low` as their comparison score. Each benchmark has 20 samples.

| Model | Modes | IFEval | GSM8K | HumanEval | MBPP |
|---|---|---:|---:|---:|---:|
| qwen3.8-27b | off / low / high | 90 / 70 / 75 | 95 / 95 / 90 | 100 / 100 / 95 | 95 / 95 / 90 |
| ornith-1.5-35b-a3b | off / low / high | 80 / 75 / 80 | 90 / 90 / 90 | 100 / 95 / 100 | 95 / 100 / 100 |
| gemma-4-26b-a4b | off / low / high | 85 / 60 / 60 | 90 / 60 / 60 | 100 / 65 / 75 | 100 / 60 / 65 |
| tiel-coder-35b-a3b | off / low / high | 80 / 70 / 70 | 85 / 90 / 90 | 95 / 100 / 100 | 95 / 100 / 95 |
| inkling-2-mini | off / low / high | 85 / 80 / 80 | 95 / 90 / 90 | 100 / 100 / 90 | 95 / 100 / 90 |
| qwen4-35b-a3b | off / low / high | 80 / 70 / 65 | 95 / 100 / 95 | 90 / 95 / 95 | 95 / 85 / 90 |
| nemotron-labs-cascade-3-30b-a3b | off / low / high | 60 / 50 / 65 | 85 / 75 / 90 | 95 / 75 / 70 | 85 / 65 / 75 |
| minicpm5-15b-a2.5b | off / low / high | 95 / 75 / 65 | 85 / 85 / 80 | 100 / 85 / 80 | 95 / 85 / 85 |
| muse-glimmer-1.5-30b | low / high | 95 / 60 | 95 / 90 | 100 / 95 | 95 / 95 |
| nanbeige4.3-3b | off / low / high | 45 / 45 / 55 | 90 / 80 / 75 | 95 / 80 / 70 | 65 / 70 / 90 |
| mistral-5-nano-95b-a7b | low / high | 65 / 80 | 85 / 85 | 100 / 100 | 95 / 95 |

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

<!-- /windows-results -->

## Context results at a glance

![Windows llama-server context performance summary](context-grid-results/windows/llama/context-grid-summary.png)

![Nanbeige partial context heatmap, with unmeasured cells blank](context-grid-results/windows/llama/nanbeige4.3-3b-next-turn-grid.png)

[Windows and Linux context analysis, Ollama charts, per-model heatmaps, and CSVs →](CONTEXT-GRID.md)

## Method in brief

- **Local evals:** 16K context, one model at a time; a speed probe with thinking off (or `low` where unsupported), short edit timings, six deterministic tasks, and three qwen3.8-judged rubric tasks. The `low` and `high` profiles apply to thinking-on runs.
- **External evals:** 20 samples each for IFEval, GSM8K, HumanEval, and MBPP in the latest Windows suite. Thinking-off scores are shared across profiles; thinking-on scores are separate. One sample is five points. HumanEval and MBPP run in Docker.
- **Context grid:** Sweep configured maximum and synthetic occupied context independently from 16K to 256K. Measure next-turn latency and decode speed, **not** long-context answer quality. Caching, model loading, and prompt accounting differ across backends; the Windows and Linux runs also used different llama.cpp builds, so this is not an isolated OS comparison.

## Assisted coding (separate suite)

[Assisted Coding Eval](ASSISTED-EVAL.md) measures whether a model can finish a real repository change independently or with up to two simulated user corrections. A third, technical hint is scored separately. The runner grades each patch in a clean Docker container and stops at the first pass. Tickets, feedback and detailed results stay outside Git. This is not part of the smoke-test scores above.

[Full Windows report](REPORT-assisted.md) · December 25–26, 2026 · 220/220 sessions scored. Each column below is cumulative.

| Model | Independent | At most 1 correction | At most 2 corrections |
|---|---:|---:|---:|
| Glimmer | 16 | 18 | **20/20** |
| Mistral Nano | 14 | 19 | **20/20** |
| Inkling | 9 | 16 | **19/20** |
| Qwen3.8 | 8 | 13 | **18/20** |
| Ornith | 2 | 4 | **14/20** |
| Qwen4 | 9 | 11 | **13/20** |
| Gemma 4 | 6 | 10 | **13/20** |
| Tiel-Coder | 6 | 9 | **12/20** |
| MiniCPM5 | 4 | 10 | **11/20** |
| Nanbeige | 3 | 6 | **8/20** |
| Nemotron | 0 | 0 | **0/20** |

Nemotron hit the turn limit in every round. The scores reflect this particular agent setup and 20 tasks; a single task moves the result by five percentage points.

## Reports and reproduction

| | Full reports | Setup |
|---|---|---|
| Windows | [Low](REPORT-low.md) · [High](REPORT-high.md) | [Windows setup](EVAL-GUIDE.md#windows) |
| Linux | [Low](REPORT-linux-low.md) · [High](REPORT-linux-high.md) | [Linux setup](README.linux.md) |

See the [eval guide](EVAL-GUIDE.md) for hardware, task definitions, scoring marks, and standalone commands, and [model candidates](MODEL-CANDIDATES.md) for weights and quantizations.

```bash
uv run e2e.py        # native Windows, with Ollama and Docker running
uv run e2e-linux.py  # Linux, with Docker running
```

Add a candidate to `config.yaml` and rerun. Unchanged measurements are reused; reports and plots are rebuilt. Use `--force` to remeasure.
