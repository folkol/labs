# Running the eval on Linux

```sh
uv run e2e-linux.py
```

This runs the models in `config.yaml` with the same `low`/`high` profiles as Windows. The published December 8 Linux reports cover the six models tested at the time. Qwen3.8 uses `xhigh` for the high profile. The speed and local tasks run for each profile; the 20-sample IFEval, GSM8K, and HumanEval benchmarks run once and feed both reports.

The script regenerates `config-linux.yaml` from `config.yaml`. It writes `results-linux-{low,high}.json`, `REPORT-linux-{low,high}.md`, and `external_logs_linux/`. It does not overwrite the Windows outputs or the November Linux results.

## Setup

- **Weights:** The script mounts unmounted NTFS partitions read-only via `udisksctl` and uses the exact files from `config.yaml`: the Qwen3.8 blob in the Windows Ollama store and the GGUFs in the Windows checkout or Hugging Face cache. If a file is missing, it stops without downloading weights. Check `lsblk -o NAME,FSTYPE,MOUNTPOINT` and mount the relevant partition read-only if automatic mounting fails.
- **llama.cpp:** The script reuses a Linux CUDA build that meets the minimum in `config.yaml` (b13604), or downloads a compatible Ubuntu build under `.bin/linux/`. If needed, it installs CUDA 13 runtime and cuBLAS libraries under `.bin/cuda13/`.
- **Judge:** Uses the configured Ollama model if available; otherwise starts llama-server on the Qwen3.8 GGUF at port `8099`. Note that judge scores from different backends need not match exactly.

While a model is running, check `nvidia-smi` to confirm that the GPU has loaded it. Reading the weights from NTFS can slow the first load, but the benchmark measures requests after the server is ready.
