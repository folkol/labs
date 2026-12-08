# Running the eval on Linux

```sh
uv run e2e-linux.py
```

This runs the same six candidates and `low`/`high` profiles as the December 8 Windows run. Qwen3.8 uses `xhigh` for the high profile. The speed and local tasks run for each profile; the 20-sample IFEval, GSM8K, and HumanEval benchmarks run once and feed both reports.

The script regenerates `config-linux.yaml` from `config.yaml`. It writes `results-linux-{low,high}.json`, `REPORT-linux-{low,high}.md`, and `external_logs_linux/`. It does not overwrite the Windows outputs or the November Linux results.

## Setup

- **Weights:** The script mounts unmounted NTFS partitions read-only via `udisksctl` and uses the exact files from `config.yaml`: the Qwen3.8 blob in the Windows Ollama store, Qwen4 in the Windows Hugging Face cache, and the other four GGUFs in the Windows checkout. If a file is missing, it stops without downloading weights. Check `lsblk -o NAME,FSTYPE,MOUNTPOINT` and mount the relevant partition read-only if automatic mounting fails.
- **llama.cpp:** The script caches Ubuntu CUDA build `b13056` under `.bin/linux/b13056/`, matching the Windows build. The older `b12633` build cannot load Qwen4. If needed, the script installs CUDA 13 runtime and cuBLAS libraries under `.bin/cuda13/`.
- **Judge:** Uses the configured Ollama model if available; otherwise starts llama-server on the Qwen3.8 GGUF at port `8099`. Note that judge scores from different backends need not match exactly.

While a model is running, check `nvidia-smi` to confirm that the GPU has loaded it. Reading the weights from NTFS can slow the first load, but the benchmark measures requests after the server is ready.
