# Running the eval on Linux

```sh
uv run e2e-linux.py --prepare-only  # resolve cached weights and check CUDA; no evals
uv run e2e-linux.py                 # run or reuse both profiles, external evals, and context grids
uv run e2e-linux.py --force         # remeasure instead of using the cache
```

This runs the models in `config.yaml` with the same `low`/`high` profiles as Windows. The December 23 Linux run covers all 11 models; see the [low report](REPORT-linux-low.md) and [high report](REPORT-linux-high.md). Qwen3.8 uses `xhigh` for the high profile. The speed and local tasks run for each profile. IFEval, GSM8K, and HumanEval run once with thinking off where supported, and with thinking on at each profile's effort. Both HumanEval and MBPP use Docker. Install and start Docker Engine with Compose v2 and make sure your user can run `docker info` and `docker compose version`. Benchmark mode fails before model preparation if those checks fail; preparation-only and serve modes do not require Docker.

`e2e-linux.py` handles Linux setup, regenerates `config-linux.yaml` from `config.yaml`, and calls the same workflow as Windows. Add a model to `config.yaml` (with a GGUF path Linux can resolve) and rerun the same command. Matching results are reused from `.eval-cache/linux/`. Linux rebuilds `results-linux-{low,high}.json` and `REPORT-linux-{low,high}.md`, logs the external runs under `external_logs/e2e-linux/`, and benchmarks the full llama.cpp context grid for each configured GGUF. Grid results and plots go to `context-grid-runs/linux/llama/`, separate from Windows and the historical results.

## Try a model without benchmarking

```sh
make list-models
make serve-model NAME=gemma-4-26b-a4b
make serve-model NAME=nanbeige4.3-3b CTX=32768 PORT=8091 ALIAS=local
```

This starts only the selected model from `config.yaml`, using the Linux eval's GGUF and CUDA setup. It won't download weights, start a judge, or change benchmark configs or results. The server listens at `http://127.0.0.1:8090/v1` by default, with the configured model name as its API alias. `CTX` defaults to `server.ctx` in `config.yaml`. Set `ALIAS` if your client expects a specific model ID. Stop the server with Ctrl+C before starting another on the same port.

You can also run `uv run e2e-linux.py --serve MODEL` directly. `make serve-ornith` still works as before.

## Context-allocation grid

`context_grid.py` measures the performance of the **next short turn** at different configured and occupied context sizes. The two axes are independent:

- **max context**: the server allocation (`llama-server -c` or Ollama `num_ctx`)
- **used context**: a synthetic conversation history filled with repeated `some random message` text

Each measured request contains the long history followed by a short next turn (`Reply with exactly: OK`). The primary metrics are next-turn end-to-end latency and decode tok/s; prompt-prefill tok/s is retained as a secondary diagnostic. This avoids treating server startup/model loading as inference performance. `--context-reserve` leaves room for template and output overhead.

The default grid is 16K, 32K, …, 256K on both axes (only cells with sufficient reserved room are run). Each cell records requested and actual prompt tokens, prompt tok/s, decode tok/s, elapsed time, VRAM, and system RAM in incremental CSV and JSON files under `context-grid-results/`.

Run Qwen3.8, Ornith, and Glimmer sequentially in one go:

```sh
make context-grid-all
```

This produces each model's CSV/JSON results plus a timestamped combined console log and run summary in `context-grid-results/`:

```text
context-grid-all-YYYYMMDD-HHMMSS.log
context-grid-all-YYYYMMDD-HHMMSS.json
context-grid-llama-MODEL-YYYYMMDD-HHMMSS.csv
context-grid-llama-MODEL-YYYYMMDD-HHMMSS.json
```

On Windows, run `uv run run-context-grid-all.py`; add `--backend ollama` to test Ollama directly. The default is llama.cpp.

Linux, using the same GGUF/CUDA resolution as the eval, can also run one model at a time:

```sh
make context-grid-linux NAME=qwen3.8-27b
make context-grid-linux NAME=ornith-1.5-35b-a3b
make context-grid-linux NAME=muse-glimmer-1.5-30b
```

Start with a small smoke grid before the full 136-cell-per-model run:

```sh
make context-grid-linux NAME=muse-glimmer-1.5-30b \
  MAX_CTXS=16k,32k,64k USED_CTXS=16k,32k,64k RUNS=1
```

Windows has a separate launcher. `llama` is the default backend and gives the cleanest max-vs-used comparison; `ollama` directly tests whether current Ollama still preallocates or develops a performance cliff:

```powershell
uv run context-grid-windows.py --model qwen3.8-27b --backend llama
uv run context-grid-windows.py --model qwen3.8-27b --backend ollama
uv run context-grid-windows.py --model ornith-1.5-35b-a3b --backend llama
uv run context-grid-windows.py --model muse-glimmer-1.5-30b --backend llama
```

For Ollama, the configured `ollama_name` is used when present. Ornith and Glimmer need corresponding Ollama tags if you want to test those through the Ollama backend; otherwise use llama.cpp. Very large rows may fail to allocate on a 32 GB GPU. Such startup/request failures are recorded and the next row continues unless `--fail-fast` is supplied.

### December 23 next-turn run

See **[Context-grid results and visualizations](CONTEXT-GRID.md)** for the summary, relative-performance and feasible-region plots, per-model heatmaps, interpretation, and commands for regenerating the same report from future Linux or Windows results.

The corrected Linux run completed all three models in 33m 57s using llama.cpp b13649 on an RTX 5090 32 GB:

| Model | Successful cells | Allocation failures | Decode range | Next-turn latency range |
|---|---:|---:|---:|---:|
| Qwen3.8 27B | 91 | 240K and 256K max context | 44.7–67.9 tok/s | 4.51–13.88 s |
| Ornith 1.5 35B A3B | 120 | none | 99.2–197.2 tok/s | 1.27–4.74 s |
| Muse Glimmer 1.5 30B | 120 | none | 70.4–83.9 tok/s | 5.66–10.49 s |

The synthetic history generator reached the requested occupancy: 16K–208K for Qwen3.8 and 16K–240K for Ornith and Glimmer. llama.cpp reported only about 16–17K `prompt_tokens` per request because its slot/prefix cache reused or shifted the existing prompt. Therefore:

- use `raw_prompt_tokens` / `requested_context` as the occupied-context axis;
- use `decode_tps` and `elapsed_s` as the primary next-turn metrics;
- treat `prompt_tokens` and `prompt_tps` as cache/new-evaluation diagnostics, not total context occupancy.

The run summary is [`context-grid-all-20261223-205348.json`](context-grid-results/context-grid-all-20261223-205348.json). Generate a plot with:

```sh
uv run plot-context-grid.py context-grid-results/context-grid-llama-ornith-1.csv
```

#### Qwen3.8

![Qwen3.8 next-turn context grid](context-grid-results/qwen3.8-next-turn-grid.png)

#### Ornith

![Ornith next-turn context grid](context-grid-results/ornith-next-turn-grid.png)

#### Glimmer

![Glimmer next-turn context grid](context-grid-results/glimmer-next-turn-grid.png)

Each image contains three heatmaps: next-turn decode speed, end-to-end next-turn latency, and process VRAM. Blank cells are combinations that were skipped because occupied context plus the safety reserve would exceed maximum context, or rows that could not allocate.

The earlier malformed run accidentally kept every prompt near 16–17K. Its allocation-only diagnostic is retained for comparison, but should not be read as a used-context grid:

![Ornith legacy allocation-only diagnostic](context-grid-results/ornith-allocated-context.png)

## Setup

- **Weights:** The script uses the exact files from `config.yaml` in place: the Qwen3.8 blob in the Windows Ollama store and the GGUFs in the Windows checkout or Hugging Face cache. If a path can't be resolved, it tries mounting unmounted NTFS data partitions read-only via `udisksctl`. It stops if any file is still missing, without downloading or copying weights. Check `lsblk -o NAME,FSTYPE,MOUNTPOINT` and mount the relevant partition read-only if automatic mounting fails.
- **llama.cpp:** The script reuses a Linux build that meets the minimum in `config.yaml` (b13604) and detects a CUDA device, or downloads an Ubuntu build and its matching runtime under `.bin/linux/`. It selects the download using the CUDA version reported by the NVIDIA driver.
- **Judge:** Uses the configured Ollama model if available; otherwise starts llama-server on the Qwen3.8 GGUF at port `8099`. Note that judge scores from different backends need not match exactly.

While a model is running, check `nvidia-smi` to confirm that the GPU has loaded it. Reading the weights from NTFS can slow the first load, but the benchmark measures requests after the server is ready.
