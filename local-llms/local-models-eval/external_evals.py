# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "inspect-ai",
#   "inspect-evals>=0.30.0",
#   "openai>=3.4.0",
#   "pyyaml",
#   "instruction_following_eval @ git+https://github.com/josejg/instruction_following_eval",
# ]
# ///
r"""IFEval, GSM8K, HumanEval, and optional MBPP via Inspect.

A pass check for basic instruction-following, word problems, and short
Python functions. Not a leaderboard run: default is 20 samples per task.

Standalone (installs Inspect into its own env, does not touch e2e):

  uv run external_evals.py
  uv run external_evals.py --models qwen3.8-27b --limit 20
  uv run external_evals.py --skip-humaneval
  uv run external_evals.py --mbpp --sandbox docker

HumanEval runs generated code. The default sandbox is "local", so that
code runs on this machine. Optional MBPP requires --sandbox docker.

e2e.py calls run_external() as phase 3. That re-invokes this file under
uv, so Inspect stays out of e2e's own dependencies.
"""
import argparse
import importlib.util
import json
import os

from gpu_watch import GpuWatch, warning_text
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
CFG = HERE / "config.yaml"
HARNESS_RESULTS = HERE / "results.json"
LOGS = HERE / "external_logs"
TASK_NAMES = ("ifeval", "gsm8k", "humaneval", "mbpp")
LLAMA_PORT = 8195


def run_external(extra_args=None):
    """Entry point for e2e. Re-runs this file under uv when Inspect is absent."""
    if importlib.util.find_spec("inspect_ai") is None:
        cmd = ["uv", "run", str(Path(__file__).resolve()), *(extra_args or [])]
        subprocess.run(cmd, cwd=HERE, check=True)
        return
    main(extra_args)


def main(argv=None):
    global CFG, LOGS
    ap = argparse.ArgumentParser(description="IFEval, GSM8K, HumanEval, and optional MBPP")
    ap.add_argument("--config", default=str(CFG))
    ap.add_argument("--models", nargs="*", help="subset of model names in config.yaml")
    ap.add_argument("--limit", type=int, default=20, help="samples per task (default 20)")
    ap.add_argument("--reasoning-effort", default="none", choices=("none", "low", "high"),
                    help="thinking mode (default: none); use a separate results copy for low/high")
    ap.add_argument("--skip-humaneval", action="store_true")
    ap.add_argument("--mbpp", action="store_true", help="also run single-turn MBPP (requires Docker sandbox)")
    ap.add_argument("--sandbox", default="local", help="coding sandbox: local or docker (MBPP requires docker)")
    ap.add_argument("--llama", default=None, help="llama-server executable")
    ap.add_argument("--out", type=Path, action="append",
                    help="harness results JSON to update (repeatable; default: results.json)")
    ap.add_argument("--logs", default=str(LOGS), help="directory for Inspect logs")
    ap.add_argument("--rescore", action="store_true",
                    help="fill the results json from logs, without running models")
    args = ap.parse_args(argv)
    if args.reasoning_effort != "none" and (not args.out or args.rescore):
        ap.error("thinking-on runs require an explicit --out and cannot use --rescore")
    CFG = Path(args.config)
    LOGS = Path(args.logs)
    outputs = args.out or [HARNESS_RESULTS]
    for path in outputs:
        if not path.is_file():
            ap.error(f"no {path} yet — run the harness eval before this")
    if args.rescore:
        for path in outputs:
            rescore_logs(path)
        return

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    models = cfg["models"]
    if args.models:
        wanted = set(args.models)
        models = [m for m in models if m["name"] in wanted]
        missing = wanted - {m["name"] for m in models}
        if missing:
            raise SystemExit(f"unknown models: {', '.join(sorted(missing))}")
    if not models:
        raise SystemExit("no models selected")

    os.environ.setdefault("OPENAI_API_KEY", "ollama")
    if args.mbpp and args.sandbox != "docker":
        ap.error("--mbpp requires --sandbox docker")
    tasks = load_tasks(include_humaneval=not args.skip_humaneval, sandbox=args.sandbox,
                       include_mbpp=args.mbpp)
    rows = []
    for m in models:
        print(f"\n=== {m['name']} ===", flush=True)
        row = eval_model(m, cfg, tasks, args, reasoning_effort=args.reasoning_effort)
        rows.append(row)
        for path in outputs:
            merge_into_harness(path, args.limit, [row])
    print_table(rows)


def load_tasks(include_humaneval, sandbox, include_mbpp=False):
    try:
        from inspect_evals.gsm8k import gsm8k
        from inspect_evals.ifeval import ifeval
    except ImportError as e:
        raise SystemExit(
            "inspect-evals is not installed. Run: uv run external_evals.py"
        ) from e
    tasks = [("ifeval", ifeval()), ("gsm8k", gsm8k())]
    if include_humaneval:
        from inspect_evals.humaneval import humaneval
        tasks.append(("humaneval", humaneval(sandbox=sandbox)))
    if include_mbpp:
        from inspect_evals.mbpp import mbpp
        tasks.append(("mbpp", mbpp(agentic=False, split="sanitized")))
    return tasks


def eval_model(m, cfg, tasks, args, *, reasoning_effort="none"):
    if reasoning_effort == "none" and not m.get("thinking_off", True):
        reason = "thinking-off evaluation is not supported by this configuration"
        print(f"  skipped: {reason}", flush=True)
        return {"name": m["name"], "tasks": {
            name: {"accuracy": None, "error": reason} for name, _ in tasks
        }, "vram": {}}

    from inspect_ai import eval as inspect_eval

    if reasoning_effort != "none":
        reasoning_effort = m.get("reasoning_effort_map", {}).get(reasoning_effort, reasoning_effort)
    proc = None
    try:
        unload_ollama(cfg)
        if m.get("runner") == "sglang":
            from official_server import start_official
            proc, base_url, model_id = start_official(m, cfg)
        elif is_llama_server(m):
            exe = args.llama or find_llama(cfg.get("server", {}).get("min_llama_build", 0))
            proc, base_url, model_id = start_llama(exe, m, cfg, reasoning_effort=reasoning_effort)
        else:
            base_url = (m.get("base_url") or cfg["ollama"]["base_url"]).rstrip("/")
            model_id = m.get("id") or m.get("ollama_name") or m["name"]
        log_dir = LOGS / safe_name(m["name"])
        log_dir.mkdir(parents=True, exist_ok=True)
        scores = {}
        with GpuWatch() as gpu:
            for task_name, task in tasks:
                print(f"  {task_name} ...", flush=True)
                try:
                    with gpu.span(task_name):
                        logs = inspect_eval(
                            task,
                            model=f"openai/{model_id}",
                            model_base_url=base_url,
                            reasoning_effort=reasoning_effort,
                            temperature=0,
                            max_tokens=2048,
                            max_connections=1,
                            limit=args.limit,
                            log_dir=str(log_dir),
                            fail_on_error=False,
                            # "full" redraws the whole window. cmd.exe flickers.
                            display="plain",
                            **({"epochs": 1} if task_name == "mbpp" else {}),
                        )
                except Exception as e:
                    scores[task_name] = {"accuracy": None, "error": str(e)}
                    print(f"  {task_name}: failed ({_plain(e)})", flush=True)
                    continue
                scores[task_name] = score_of(logs, task_name)
                acc = scores[task_name]["accuracy"]
                line = f"  {task_name}: " + ("—" if acc is None else f"{acc:.0%}")
                info = gpu.spilled(task_name)
                if info:
                    line += f"  {warning_text(info)}"
                print(line, flush=True)
            vram = gpu.results
        return {"name": m["name"], "model_id": model_id, "tasks": scores, "vram": vram,
                "reasoning_effort": reasoning_effort}
    finally:
        if proc:
            stop_server(proc)
        unload_ollama(cfg)


# IFEval has no metric named "accuracy". Prompt-level strict is the usual headline number.
METRIC_FOR = {"ifeval": "prompt_strict_acc"}


def score_of(logs, task_name):
    log = logs[0] if isinstance(logs, list) else logs
    status = getattr(log, "status", None)
    if status and status != "success":
        err = getattr(log, "error", None)
        return {"accuracy": None, "error": str(err or status), "metric": None}
    want = METRIC_FOR.get(task_name, "accuracy")
    results = getattr(log, "results", None)
    if task_name in ("humaneval", "mbpp"):
        total = getattr(results, "total_samples", 0)
        completed = getattr(results, "completed_samples", 0)
        if total and completed < total:
            return {"accuracy": None, "error": f"only {completed}/{total} samples completed; see the Inspect log",
                    "metric": None}
    scores = getattr(results, "scores", None) or []
    for score in scores:
        metrics = getattr(score, "metrics", {}) or {}
        acc = metrics.get(want)
        if acc is not None:
            return {"accuracy": round(float(acc.value), 4), "error": None, "metric": want}
    return {"accuracy": None, "error": f"no {want} metric for {task_name}", "metric": want}


def rescore_logs(path):
    """Read finished .eval logs into a harness results file."""
    from inspect_ai.log import read_eval_log

    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    data = json.loads(path.read_text(encoding="utf-8"))
    by_name = {r["name"]: r for r in data}
    filled = 0
    for m in cfg["models"]:
        target = by_name.get(m["name"])
        folder = LOGS / safe_name(m["name"])
        if target is None or not folder.exists():
            continue
        latest = {}
        for log_path in folder.glob("*.eval"):
            for task_name in TASK_NAMES:
                if f"_{task_name}_" in log_path.name and (
                    task_name not in latest or log_path.stat().st_mtime > latest[task_name].stat().st_mtime
                ):
                    latest[task_name] = log_path
        for task_name, log_path in latest.items():
            log = read_eval_log(str(log_path))
            info = score_of(log, task_name)
            if info["accuracy"] is None:
                print(f"  {m['name']}/{task_name}: {info['error']}", flush=True)
                continue
            n = len(getattr(log, "samples", None) or [])
            target.setdefault("tasks", {})[task_name] = {
                "score": round(info["accuracy"] * 100),
                "details": {"samples": n or None, "error": None, "metric": info["metric"]},
            }
            print(f"  {m['name']}/{task_name}: {info['accuracy']:.0%}", flush=True)
            filled += 1
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"updated {path} ({filled} scores)", flush=True)


def is_llama_server(m):
    if m.get("runner") in ("sglang", "ollama"):
        return False
    return m.get("runner") == "llama_server" or not (m.get("base_url") and (m.get("id") or m.get("ollama_name")))


def find_llama(minimum=0):
    from e2e import llama_meets_build

    found = shutil.which("llama-server")
    if found and llama_meets_build(found, minimum):
        return found
    name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    for exe in (HERE / ".bin").rglob(name):
        if exe.is_file() and llama_meets_build(exe, minimum):
            return str(exe)
    raise SystemExit(f"llama-server >= b{minimum} not found on PATH or under .bin/")


def start_llama(exe, m, cfg, *, reasoning_effort="none"):
    gguf = Path(m["gguf"])
    if not gguf.is_absolute():
        gguf = HERE / gguf
    if not gguf.exists():
        raise SystemExit(f"missing gguf: {gguf}")
    server = cfg.get("server") or {}
    LOGS.mkdir(parents=True, exist_ok=True)
    logf = open(LOGS / f"llama_{LLAMA_PORT}.log", "ab")
    proc = subprocess.Popen(
        [exe, "-m", str(gguf), "-ngl", "99", "-c", str(server.get("ctx", 16384)),
         "-t", str(server.get("threads", 12)), "--port", str(LLAMA_PORT),
         "--no-webui", "--reasoning-effort", reasoning_effort],
        stdout=logf, stderr=subprocess.STDOUT,
    )
    base_url = f"http://127.0.0.1:{LLAMA_PORT}/v1"
    for _ in range(180):
        if proc.poll() is not None:
            raise RuntimeError(f"llama-server exited; see {LOGS / f'llama_{LLAMA_PORT}.log'}")
        try:
            data = http_json(f"{base_url}/models")
            model_id = data["data"][0]["id"]
            return proc, base_url, model_id
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError):
            time.sleep(1)
    proc.kill()
    raise RuntimeError(f"llama-server on port {LLAMA_PORT} did not become ready")


def stop_server(proc):
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def ollama_host(cfg):
    base = ((cfg.get("ollama") or {}).get("base_url") or "").rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    return base


def unload_ollama(cfg):
    host = ollama_host(cfg)
    if not host:
        return
    try:
        loaded = http_json(f"{host}/api/ps").get("models") or []
    except (urllib.error.URLError, TimeoutError):
        return
    for m in loaded:
        name = m.get("name") or m.get("model")
        if not name:
            continue
        print(f"  unloading {name}", flush=True)
        try:
            http_json(f"{host}/api/generate", {"model": name, "keep_alive": 0}, timeout=60)
        except (urllib.error.URLError, TimeoutError):
            pass


def http_json(url, body=None, timeout=5):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def merge_into_harness(path, limit, rows):
    """Fold sampled scores into a harness results file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    by_name = {r["name"]: r for r in data}
    for row in rows:
        target = by_name.get(row["name"])
        if target is None:
            print(f"  {row['name']} is not in {path.name}; skipped", flush=True)
            continue
        for task_name, info in row["tasks"].items():
            acc = info.get("accuracy")
            details = {"samples": limit, "error": info.get("error")}
            if row.get("reasoning_effort", "none") != "none":
                details["reasoning_effort"] = row["reasoning_effort"]
            target.setdefault("tasks", {})[task_name] = {
                "score": None if acc is None else round(acc * 100),
                "details": details,
            }
        if row.get("vram"):
            target.setdefault("vram", {}).update(row["vram"])
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"updated {path}", flush=True)


def print_table(rows):
    names = []
    for row in rows:
        for name in row["tasks"]:
            if name not in names:
                names.append(name)
    print("\n" + "=" * 72)
    print(f"{'model':<24}" + "".join(f"{n:>12}" for n in names))
    for row in rows:
        cells = []
        for name in names:
            acc = (row["tasks"].get(name) or {}).get("accuracy")
            cells.append(f"{'—':>12}" if acc is None else f"{acc:>11.0%}")
        print(f"{row['name']:<24}" + "".join(cells))


def _plain(exc):
    return str(exc).replace("[bold]", "").replace("[/bold]", "")


def safe_name(name):
    return "".join(c if c.isalnum() or c in "-._" else "_" for c in name)


if __name__ == "__main__":
    main()
