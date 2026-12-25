# Context-grid results

This benchmark asks how a short **next turn** performs as two independent quantities change:

- **Occupied context:** the synthetic conversation history already supplied to the model.
- **Maximum context:** the context capacity allocated when the server starts.

## Windows results

The Windows RTX 5090 run completed on **2026-12-25** after resuming from a reboot. The direct run used llama.cpp **b13638**. **Ollama 0.40.25** covered the four matching local tags; it estimates history occupancy rather than tokenizing it before each request. The Ollama charts use whole-GPU VRAM sampled after each request because model-only VRAM was not recorded.

The full grid has 120 valid max/occupied combinations per model. One startup error can leave several cells unmeasured. Large successful allocations can still be slow or spill into system memory.

### Windows llama-server

![Windows llama context performance summary](context-grid-results/windows/llama/context-grid-summary.png)

[relative performance](context-grid-results/windows/llama/context-grid-relative-performance.png) · [feasible region](context-grid-results/windows/llama/context-grid-feasible-region.png)

| Model | Successful cells | Startup / request errors | Largest successful maximum | Data |
|---|---:|---:|---:|---|
| gemma-4-26b-a4b | 107 | 1 / 0 | 256K | [CSV](context-grid-results/windows/llama/gemma-4-26b-a4b.csv) · [heatmap](context-grid-results/windows/llama/gemma-4-26b-a4b-next-turn-grid.png) |
| inkling-2-mini | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/inkling-2-mini.csv) · [heatmap](context-grid-results/windows/llama/inkling-2-mini-next-turn-grid.png) |
| minicpm5-15b-a2.5b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/minicpm5-15b-a2.5b.csv) · [heatmap](context-grid-results/windows/llama/minicpm5-15b-a2.5b-next-turn-grid.png) |
| mistral-5-nano-95b-a7b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/mistral-5-nano-95b-a7b.csv) · [heatmap](context-grid-results/windows/llama/mistral-5-nano-95b-a7b-next-turn-grid.png) |
| muse-glimmer-1.5-30b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/muse-glimmer-1.5-30b.csv) · [heatmap](context-grid-results/windows/llama/muse-glimmer-1.5-30b-next-turn-grid.png) |
| nanbeige4.3-3b (partial) | 76 | 0 / 0 | 208K | [CSV](context-grid-results/windows/llama/nanbeige4.3-3b.csv) · [heatmap](context-grid-results/windows/llama/nanbeige4.3-3b-next-turn-grid.png) |
| nemotron-labs-cascade-3-30b-a3b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/nemotron-labs-cascade-3-30b-a3b.csv) · [heatmap](context-grid-results/windows/llama/nemotron-labs-cascade-3-30b-a3b-next-turn-grid.png) |
| ornith-1.5-35b-a3b | 116 | 1 / 0 | 256K | [CSV](context-grid-results/windows/llama/ornith-1.5-35b-a3b.csv) · [heatmap](context-grid-results/windows/llama/ornith-1.5-35b-a3b-next-turn-grid.png) |
| qwen3.8-27b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/qwen3.8-27b.csv) · [heatmap](context-grid-results/windows/llama/qwen3.8-27b-next-turn-grid.png) |
| qwen4-35b-a3b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/qwen4-35b-a3b.csv) · [heatmap](context-grid-results/windows/llama/qwen4-35b-a3b-next-turn-grid.png) |
| tiel-coder-35b-a3b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/llama/tiel-coder-35b-a3b.csv) · [heatmap](context-grid-results/windows/llama/tiel-coder-35b-a3b-next-turn-grid.png) |

The Nanbeige sweep was stopped after 76 cells. The missing cells are blank, not failures; its local and external evals completed. At the same 16K occupancy, next-turn latency jumped from **2.17 s** at 144K maximum to **182 s** at 160K. At 64K occupancy it rose from **8.11 s** to **1,092 s**. The GGUF is only 2.6 GiB, but that does not include the KV cache or the inference buffers, which grow with the configured context. At 208K maximum Windows reported 29.6 GiB of dedicated and 9.4 GiB of shared GPU memory for llama-server. The abrupt change at fixed occupancy points to GPU memory spilling into system RAM, not to the model simply having more input to process.

### Windows Ollama

![Windows ollama context performance summary](context-grid-results/windows/ollama/context-grid-summary.png)

[relative performance](context-grid-results/windows/ollama/context-grid-relative-performance.png) · [feasible region](context-grid-results/windows/ollama/context-grid-feasible-region.png)

| Model | Successful cells | Startup / request errors | Largest successful maximum | Data |
|---|---:|---:|---:|---|
| gemma-4-26b-a4b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/ollama/gemma-4-26b-a4b.csv) · [heatmap](context-grid-results/windows/ollama/gemma-4-26b-a4b-next-turn-grid.png) |
| ornith-1.5-35b-a3b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/ollama/ornith-1.5-35b-a3b.csv) · [heatmap](context-grid-results/windows/ollama/ornith-1.5-35b-a3b-next-turn-grid.png) |
| qwen3.8-27b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/ollama/qwen3.8-27b.csv) · [heatmap](context-grid-results/windows/ollama/qwen3.8-27b-next-turn-grid.png) |
| tiel-coder-35b-a3b | 120 | 0 / 0 | 256K | [CSV](context-grid-results/windows/ollama/tiel-coder-35b-a3b.csv) · [heatmap](context-grid-results/windows/ollama/tiel-coder-35b-a3b-next-turn-grid.png) |

At 16K requested occupancy, Qwen on direct Windows llama-server went from **46.6 tok/s and 4.6 s** at 32K maximum to **1.8 tok/s and 302.5 s** at 256K maximum. In Ollama, the matching cells went from **28.3 to 7.9 tok/s**, while total request time stayed around **20–23 s**. These measurements include the runner's caching behavior; Ollama and llama-server also estimate or account for prompt tokens differently. The historical Linux run used a different llama.cpp build and failed to allocate Qwen at 240K and 256K, so this is not an isolated OS comparison.

## Linux results

The December 23 Linux run used direct llama.cpp b13649 on an RTX 5090 32 GB. It completed 120 cells each for Ornith and Glimmer. Qwen completed 91 cells and failed to allocate at 240K and 256K maximum context.

## Summary

![Context performance summary](context-grid-results/context-grid-summary.png)

The four panels show:

1. **Decode speed versus occupied context.** All models slow gradually as the history grows; there is no abrupt throughput cliff.
2. **Decode speed versus maximum context at fixed 16K occupancy.** These lines are mostly flat, indicating that unused allocated context has little direct decode cost.
3. **End-to-end next-turn latency.** Latency rises smoothly with occupied context because more history must be handled.
4. **VRAM versus maximum context.** Maximum allocation has a clear memory cost even when the occupied context is small.

## Relative performance

![Relative context performance](context-grid-results/context-grid-relative-performance.png)

This normalizes each model to its smallest occupied-context result. It makes the gradual scaling visible without the models' different absolute decode rates obscuring one another.

## Feasible region

![Feasible context region](context-grid-results/context-grid-feasible-region.png)

Green cells completed. Red cells represent an unavailable maximum-context row or allocation failure. Blank cells are invalid combinations where occupied context plus the safety reserve exceeds maximum context. Qwen's practical boundary on this GPU is below 240K because its recurrent-state/KV allocations exhaust VRAM.

## Per-model heatmaps

### Qwen3.8

![Qwen3.8 next-turn context grid](context-grid-results/qwen3.8-next-turn-grid.png)

### Ornith

![Ornith next-turn context grid](context-grid-results/ornith-next-turn-grid.png)

### Muse Glimmer

![Glimmer next-turn context grid](context-grid-results/glimmer-next-turn-grid.png)

Each model image shows next-turn decode speed, end-to-end latency, and process VRAM over the full grid.

## Interpretation

The Linux llama.cpp results do **not** show the memory-thrashing cliff originally observed with older Windows Ollama configurations:

- Increasing maximum context mainly increases VRAM allocation.
- At a fixed occupied context, decode speed is nearly unchanged across maximum-context settings.
- Increasing actual occupied context causes smooth decode degradation and latency growth.
- Qwen eventually fails allocation cleanly rather than entering a long progressively thrashing region.

This conclusion applies to direct llama.cpp on Linux. Run the same scripts with the Windows Ollama backend to test Ollama's current runner and memory-management behavior.

The synthetic history reached the requested occupancy. llama.cpp reported only about 16–17K `prompt_tokens` per request because its slot/prefix cache reused or shifted the prefix. Use `raw_prompt_tokens` or `requested_context` for occupancy; use `decode_tps` and `elapsed_s` for next-turn performance.

## Regenerating the plots

The full `uv run e2e.py` (Windows) and `uv run e2e-linux.py` (Linux) workflows benchmark every configured GGUF and regenerate the heatmaps and cross-model plots in `context-grid-runs/<os>/<backend>/plots/`. Windows also measures models whose Ollama tags are installed. Reruns reuse unchanged grids; use `--force` to remeasure. The standalone commands below still work for historical results or a grid-only run.

Generate per-model heatmaps from any result CSV. Add `--full-sweep` to show the full 16K–256K axes for a partial run; unmeasured cells stay blank. In the feasibility chart, red means a recorded error, not a skipped cell.

```sh
uv run plot-context-grid.py context-grid-results/context-grid-llama-ornith-1.csv
```

Generate all cross-model summary plots from the newest result CSV for each model:

```sh
uv run plot-context-summary.py --input-dir context-grid-results
```

Or provide explicit CSVs, which is useful when comparing a Windows result directory:

```powershell
uv run plot-context-summary.py `
  windows-results/context-grid-ollama-qwen3.8-27b.csv `
  windows-results/context-grid-ollama-ornith-1.5-35b-a3b.csv `
  windows-results/context-grid-ollama-muse-glimmer-1.5-30b.csv `
  --output-dir windows-results
```

Run the benchmark on Windows through direct llama.cpp:

```powershell
uv run run-context-grid-all.py --backend llama --output-dir windows-results
```

Or test Ollama itself:

```powershell
uv run run-context-grid-all.py --backend ollama --output-dir windows-ollama-results
```

Ornith and Glimmer require corresponding Ollama tags for the Ollama run.
