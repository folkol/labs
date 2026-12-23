# Running the eval on Linux

```sh
uv run e2e-linux.py --prepare-only  # resolve cached weights and check CUDA; no evals
uv run e2e-linux.py                 # run both profiles
```

This runs the models in `config.yaml` with the same `low`/`high` profiles as Windows. The December 23 Linux run covers all 11 models; see the [low report](REPORT-linux-low.md) and [high report](REPORT-linux-high.md). Qwen3.8 uses `xhigh` for the high profile. The speed and local tasks run for each profile; the 20-sample IFEval, GSM8K, and HumanEval benchmarks run once and feed both reports.

`e2e-linux.py` handles Linux setup, regenerates `config-linux.yaml` from `config.yaml`, and calls the same `run_pipeline()` in `e2e.py` as the Windows entry point. Change benchmark phases or profiles there, not in the Linux adapter. Linux writes `results-linux-{low,high}.json`, `REPORT-linux-{low,high}.md`, and `external_logs_linux/` without overwriting the Windows outputs or the November Linux results.

## Setup

- **Weights:** The script uses the exact files from `config.yaml` in place: the Qwen3.8 blob in the Windows Ollama store and the GGUFs in the Windows checkout or Hugging Face cache. If a path can't be resolved, it tries mounting unmounted NTFS data partitions read-only via `udisksctl`. It stops if any file is still missing, without downloading or copying weights. Check `lsblk -o NAME,FSTYPE,MOUNTPOINT` and mount the relevant partition read-only if automatic mounting fails.
- **llama.cpp:** The script reuses a Linux build that meets the minimum in `config.yaml` (b13604) and detects a CUDA device, or downloads an Ubuntu build and its matching runtime under `.bin/linux/`. It selects the download using the CUDA version reported by the NVIDIA driver.
- **Judge:** Uses the configured Ollama model if available; otherwise starts llama-server on the Qwen3.8 GGUF at port `8099`. Note that judge scores from different backends need not match exactly.

While a model is running, check `nvidia-smi` to confirm that the GPU has loaded it. Reading the weights from NTFS can slow the first load, but the benchmark measures requests after the server is ready.
