# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Measure prompt/decode speed over a server-context x used-context grid.

The llama.cpp backend restarts llama-server for every maximum context, then
reuses it for all requested prompt sizes. The Ollama backend requests num_ctx
per maximum-context row. Results are written incrementally so interrupted long
runs remain useful.
"""
import argparse
import csv
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests
import yaml

HERE = Path(__file__).resolve().parent
DEFAULT_CONTEXTS = ",".join(str(16384 * n) for n in range(1, 17))
DEFAULT_PROMPT = "some random message"


def parse_sizes(text):
    out = []
    for value in text.split(","):
        value = value.strip().lower()
        if not value:
            continue
        scale = 1024 if value.endswith("k") else 1
        value = value.removesuffix("k")
        size = int(value) * scale
        if size <= 0:
            raise argparse.ArgumentTypeError("context sizes must be positive")
        out.append(size)
    if not out:
        raise argparse.ArgumentTypeError("provide at least one context size")
    return sorted(set(out))


def configured_model(name, cfg_path):
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    model = next((m for m in cfg["models"] if m["name"] == name), None)
    if model is None:
        names = ", ".join(m["name"] for m in cfg["models"])
        raise SystemExit(f"unknown model {name!r}; configured models: {names}")
    return cfg, model


def resolve_gguf(model, cfg_path):
    path = Path(model.get("gguf") or "")
    if not path.is_absolute():
        path = cfg_path.parent / path
    if not path.is_file():
        raise SystemExit(f"GGUF not found: {path}\nRun the Linux wrapper there, or update {cfg_path}.")
    return path.resolve()


def wait_ready(proc, url, log_path, timeout=600):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited with {proc.returncode}; see {log_path}")
        try:
            response = requests.get(url + "/models", timeout=2)
            if response.ok:
                models = response.json().get("data") or []
                return models[0]["id"]
        except (requests.RequestException, ValueError, KeyError):
            pass
        time.sleep(1)
    proc.kill()
    raise RuntimeError(f"server did not become ready; see {log_path}")


def start_llama_server(exe, gguf, model_name, max_ctx, port, threads, log_dir):
    log_path = log_dir / f"server-{model_name}-{max_ctx}.log"
    log_file = open(log_path, "wb")
    command = [str(exe), "-m", str(gguf), "--alias", model_name, "--jinja",
               "-ngl", "99", "-c", str(max_ctx), "-t", str(threads),
               "--host", "127.0.0.1", "--port", str(port), "--no-webui"]
    proc = subprocess.Popen(command, stdout=log_file, stderr=subprocess.STDOUT)
    try:
        model_id = wait_ready(proc, f"http://127.0.0.1:{port}/v1", log_path)
        return proc, log_file, model_id, command, log_path
    except Exception:
        log_file.close()
        raise


def stop_process(proc, log_file):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    log_file.close()


def gpu_memory_mb(pid=None):
    smi = shutil.which("nvidia-smi")
    if not smi:
        return None
    if pid is not None:
        query = [smi, "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"]
        try:
            for line in subprocess.check_output(query, text=True, timeout=10).splitlines():
                found_pid, memory = (part.strip() for part in line.split(",", 1))
                if int(found_pid) == pid:
                    return int(memory)
        except (subprocess.SubprocessError, ValueError):
            pass
    try:
        values = subprocess.check_output(
            [smi, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True, timeout=10).splitlines()
        return sum(int(v.strip()) for v in values)
    except (subprocess.SubprocessError, ValueError):
        return None


def system_memory_mb():
    if sys.platform == "win32":
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command",
                 "(Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                 "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"],
                text=True, timeout=10).splitlines()
            total_kb, free_kb = map(int, out[-2:])
            return round((total_kb - free_kb) / 1024)
        except (subprocess.SubprocessError, ValueError):
            return None
    try:
        info = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, value = line.split(":", 1)
            info[key] = int(value.split()[0])
        return round((info["MemTotal"] - info["MemAvailable"]) / 1024)
    except (OSError, KeyError, ValueError):
        return None


def ollama_loaded_memory(base, model):
    try:
        rows = requests.get(base + "/api/ps", timeout=10).json().get("models") or []
        row = next((r for r in rows if r.get("name") == model or r.get("model") == model), None)
        if not row:
            return None, None
        return row.get("size_vram"), row.get("size")
    except (requests.RequestException, ValueError):
        return None, None


def unload_ollama(base, model):
    try:
        requests.post(base + "/api/generate",
                      json={"model": model, "keep_alive": 0}, timeout=120).raise_for_status()
    except requests.RequestException:
        pass


def make_prompt(tokenizer_url, model, target_tokens, seed, cache):
    """Build text whose raw token count is close to target_tokens.

    Expansion and contraction are both supported; the previous implementation
    could only shrink and therefore accidentally capped every prompt near 16K.
    """
    if target_tokens in cache:
        return cache[target_tokens]
    if target_tokens < 256:
        raise ValueError("used context must be at least 256 tokens")
    unit = seed.strip() + "\n"
    text = unit * max(1, target_tokens // 4)
    tokenize_url = tokenizer_url + "/tokenize"
    count = 0
    for _ in range(12):
        response = requests.post(tokenize_url, json={"model": model, "content": text}, timeout=300)
        response.raise_for_status()
        count = len(response.json()["tokens"])
        if abs(count - target_tokens) <= max(16, target_tokens // 1000):
            break
        wanted_chars = max(len(unit), int(len(text) * target_tokens / max(count, 1)))
        if wanted_chars > len(text):
            repeats = (wanted_chars + len(unit) - 1) // len(unit)
            text = (unit * repeats)[:wanted_chars]
        else:
            text = text[:wanted_chars]
    cache[target_tokens] = (text, count)
    return cache[target_tokens]


def extract_timings(payload):
    timings = payload.get("timings") or {}
    prompt_n = timings.get("prompt_n") or timings.get("prompt_tokens")
    predicted_n = timings.get("predicted_n") or timings.get("tokens_predicted")
    prompt_ms = timings.get("prompt_ms")
    predicted_ms = timings.get("predicted_ms")
    prompt_tps = timings.get("prompt_per_second") or timings.get("prompt_tokens_per_second")
    decode_tps = timings.get("predicted_per_second") or timings.get("tokens_per_second")
    return prompt_n, predicted_n, prompt_ms, predicted_ms, prompt_tps, decode_tps


def run_openai(url, model, messages, max_tokens, timeout):
    body = {"model": model, "stream": False, "temperature": 0,
            "max_tokens": max_tokens, "reasoning_effort": "none", "thinking": False,
            "messages": messages}
    started = time.perf_counter()
    response = requests.post(url + "/chat/completions", json=body, timeout=timeout)
    elapsed = time.perf_counter() - started
    response.raise_for_status()
    payload = response.json()
    prompt_n, predicted_n, prompt_ms, predicted_ms, prompt_tps, decode_tps = extract_timings(payload)
    usage = payload.get("usage") or {}
    prompt_n = prompt_n or usage.get("prompt_tokens")
    predicted_n = predicted_n or usage.get("completion_tokens")
    if prompt_tps is None and prompt_n and prompt_ms:
        prompt_tps = prompt_n / (prompt_ms / 1000)
    if decode_tps is None and predicted_n and predicted_ms:
        decode_tps = predicted_n / (predicted_ms / 1000)
    if decode_tps is None and predicted_n:
        decode_tps = predicted_n / elapsed
    return {"elapsed_s": elapsed, "prompt_tokens": prompt_n,
            "completion_tokens": predicted_n, "prompt_tps": prompt_tps,
            "decode_tps": decode_tps}


def run_ollama(base, model, messages, max_tokens, max_ctx, timeout):
    body = {"model": model, "stream": False, "keep_alive": -1, "think": False,
            "messages": messages, "options": {"num_ctx": max_ctx, "num_predict": max_tokens,
                                                "temperature": 0}}
    started = time.perf_counter()
    response = requests.post(base + "/api/chat", json=body, timeout=timeout)
    elapsed = time.perf_counter() - started
    response.raise_for_status()
    payload = response.json()
    prompt_n = payload.get("prompt_eval_count")
    predicted_n = payload.get("eval_count")
    prompt_ns = payload.get("prompt_eval_duration")
    predicted_ns = payload.get("eval_duration")
    return {"elapsed_s": elapsed, "prompt_tokens": prompt_n,
            "completion_tokens": predicted_n,
            "prompt_tps": prompt_n / (prompt_ns / 1e9) if prompt_n and prompt_ns else None,
            "decode_tps": predicted_n / (predicted_ns / 1e9) if predicted_n and predicted_ns else None}


def write_results(rows, stem, metadata):
    json_path = stem.with_suffix(".json")
    csv_path = stem.with_suffix(".csv")
    json_path.write_text(json.dumps({"metadata": metadata, "results": rows}, indent=2), encoding="utf-8")
    if rows:
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def benchmark(args):
    cfg_path = Path(args.config).resolve()
    cfg, model = configured_model(args.model, cfg_path)
    max_contexts = parse_sizes(args.max_contexts)
    used_contexts = parse_sizes(args.used_contexts)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_dir = out_dir / "logs"
    log_dir.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    stem = out_dir / f"context-grid-{args.backend}-{args.model}-{stamp}"
    metadata = {"model": args.model, "backend": args.backend, "platform": platform.platform(),
                "max_contexts": max_contexts, "used_contexts": used_contexts,
                "decode_tokens": args.decode_tokens, "runs": args.runs,
                "measurement": "next turn after preloading the requested context",
                "prompt_seed": args.prompt, "config": str(cfg_path)}
    rows = []
    prompt_cache = {}

    if args.backend == "llama":
        gguf = resolve_gguf(model, cfg_path)
        exe = Path(args.llama_server) if args.llama_server else None
        if not exe:
            candidate = shutil.which("llama-server")
            if candidate:
                exe = Path(candidate)
            else:
                pattern = "llama-server.exe" if sys.platform == "win32" else "llama-server"
                choices = sorted((HERE / ".bin").rglob(pattern), reverse=True)
                exe = choices[0] if choices else None
        if not exe or not exe.is_file():
            raise SystemExit("llama-server not found; pass --llama-server PATH")
        metadata.update({"gguf": str(gguf), "llama_server": str(exe)})

    for max_ctx in max_contexts:
        proc = log_file = None
        try:
            if args.backend == "llama":
                proc, log_file, model_id, command, log_path = start_llama_server(
                    exe, gguf, args.model, max_ctx, args.port, args.threads, log_dir)
                base = f"http://127.0.0.1:{args.port}/v1"
                tokenizer_base = f"http://127.0.0.1:{args.port}"
                row_vram = gpu_memory_mb(proc.pid)
                row_ram = system_memory_mb()
                metadata.setdefault("commands", {})[str(max_ctx)] = command
            else:
                base = args.ollama_url.rstrip("/")
                model_id = model.get("ollama_name") or args.model
                unload_ollama(base, model_id)
                tokenizer_base = None
                row_vram = row_ram = None

            for used_ctx in used_contexts:
                # Leave room for chat-template overhead, the preload acknowledgement,
                # the measured user turn, and its completion.
                if used_ctx + args.context_reserve > max_ctx:
                    continue
                if args.backend == "llama":
                    prompt, raw_prompt_tokens = make_prompt(
                        tokenizer_base, model_id, used_ctx, args.prompt, prompt_cache)
                else:
                    prompt = (args.prompt.strip() + "\n") * max(1, used_ctx // 4)
                    raw_prompt_tokens = None
                for run in range(1, args.runs + 1):
                    print(f"[{args.model}] max={max_ctx} used={used_ctx} run={run}/{args.runs}", flush=True)
                    before_vram = gpu_memory_mb(proc.pid if proc else None)
                    before_ram = system_memory_mb()
                    try:
                        history = [
                            {"role": "user", "content": prompt},
                            {"role": "assistant", "content": "Context loaded."},
                            {"role": "user", "content": args.next_turn},
                        ]
                        if args.backend == "llama":
                            # The long history represents an already accumulated
                            # conversation. This request measures the next turn at that
                            # context occupancy; prompt_tps is secondary, while decode_tps
                            # and elapsed_s are the primary next-turn metrics.
                            result = run_openai(base, model_id, history,
                                                args.decode_tokens, args.timeout)
                            loaded_vram, loaded_size = None, None
                        else:
                            result = run_ollama(base, model_id, history, args.decode_tokens,
                                                max_ctx, args.timeout)
                            loaded_vram, loaded_size = ollama_loaded_memory(base, model_id)
                        status, error = "ok", ""
                    except Exception as exc:
                        result = {"elapsed_s": None, "prompt_tokens": None,
                                  "completion_tokens": None, "prompt_tps": None, "decode_tps": None}
                        loaded_vram = loaded_size = None
                        status, error = "error", str(exc)
                    rows.append({"backend": args.backend, "model": args.model,
                                 "max_context": max_ctx, "requested_context": used_ctx,
                                 "raw_prompt_tokens": raw_prompt_tokens,
                                 "run": run, "status": status, "prompt_tokens": result["prompt_tokens"],
                                 "completion_tokens": result["completion_tokens"],
                                 "prompt_tps": result["prompt_tps"], "decode_tps": result["decode_tps"],
                                 "elapsed_s": result["elapsed_s"], "vram_before_mb": before_vram,
                                 "vram_after_mb": gpu_memory_mb(proc.pid if proc else None),
                                 "ram_before_mb": before_ram, "ram_after_mb": system_memory_mb(),
                                 "ollama_size_vram_bytes": loaded_vram,
                                 "ollama_size_bytes": loaded_size, "error": error})
                    write_results(rows, stem, metadata)
        except Exception as exc:
            rows.append({"backend": args.backend, "model": args.model,
                         "max_context": max_ctx, "requested_context": None,
                         "raw_prompt_tokens": None, "run": None,
                         "status": "startup_error", "prompt_tokens": None, "completion_tokens": None,
                         "prompt_tps": None, "decode_tps": None, "elapsed_s": None,
                         "vram_before_mb": None, "vram_after_mb": None,
                         "ram_before_mb": None, "ram_after_mb": None,
                         "ollama_size_vram_bytes": None, "ollama_size_bytes": None, "error": str(exc)})
            write_results(rows, stem, metadata)
            print(f"max context {max_ctx} failed: {exc}", file=sys.stderr)
            if args.fail_fast:
                raise
        finally:
            if proc is not None:
                stop_process(proc, log_file)
            if args.backend == "ollama":
                unload_ollama(args.ollama_url.rstrip("/"), model.get("ollama_name") or args.model)
    print(f"wrote {stem.with_suffix('.csv')} and {stem.with_suffix('.json')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="model name from config.yaml")
    parser.add_argument("--backend", choices=("llama", "ollama"), default="llama")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--llama-server", help="path to llama-server[.exe]")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--max-contexts", default=DEFAULT_CONTEXTS,
                        help="comma-separated server context sizes; k suffix allowed")
    parser.add_argument("--used-contexts", default=DEFAULT_CONTEXTS,
                        help="comma-separated requested prompt sizes; k suffix allowed")
    parser.add_argument("--decode-tokens", type=int, default=128)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--prompt", default=DEFAULT_PROMPT,
                        help="text repeated to fill the requested context")
    parser.add_argument("--next-turn", default="Reply with exactly: OK",
                        help="short turn measured after the long context")
    parser.add_argument("--context-reserve", type=int, default=1024,
                        help="tokens reserved for template/next-turn/output overhead")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--output-dir", default="context-grid-results")
    parser.add_argument("--fail-fast", action="store_true")
    benchmark(parser.parse_args())


if __name__ == "__main__":
    main()
