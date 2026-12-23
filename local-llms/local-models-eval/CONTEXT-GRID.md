# Context-grid results

This benchmark asks how a short **next turn** performs as two independent quantities change:

- **Occupied context:** the synthetic conversation history already supplied to the model.
- **Maximum context:** the context capacity allocated when the server starts.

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

Generate per-model heatmaps from any result CSV:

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
