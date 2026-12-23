# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Run the context grid for Qwen3.8, Ornith, and Glimmer in one command.

Each model writes its normal CSV/JSON result files. This orchestrator also
writes one timestamped combined console log and a machine-readable run summary.
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

MODELS = ("qwen3.8-27b", "ornith-1.5-35b-a3b", "muse-glimmer-1.5-30b")
DEFAULT_CONTEXTS = ",".join(str(16384 * n) for n in range(1, 17))


def tee_process(command, log):
    log.write("\n$ " + subprocess.list2cmdline(command) + "\n")
    log.flush()
    print("\n$ " + subprocess.list2cmdline(command), flush=True)
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", bufsize=1)
    for line in proc.stdout:
        print(line, end="", flush=True)
        log.write(line)
        log.flush()
    return proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--backend", choices=("llama", "ollama"), default="llama",
                        help="Windows backend; Linux always uses llama.cpp")
    parser.add_argument("--max-contexts", default=DEFAULT_CONTEXTS)
    parser.add_argument("--used-contexts", default=DEFAULT_CONTEXTS)
    parser.add_argument("--decode-tokens", type=int, default=128)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--prompt", default="some random message")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--output-dir", default="context-grid-results")
    parser.add_argument("--fail-fast", action="store_true")
    args = parser.parse_args()

    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log_path = output / f"context-grid-all-{stamp}.log"
    summary_path = output / f"context-grid-all-{stamp}.json"
    launcher = "context-grid-windows.py" if sys.platform == "win32" else "context-grid-linux.py"
    launcher_path = Path(__file__).with_name(launcher)
    started = time.time()
    summary = {
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "platform": platform.platform(),
        "launcher": launcher,
        "backend": args.backend if sys.platform == "win32" else "llama",
        "models": [],
        "max_contexts": args.max_contexts,
        "used_contexts": args.used_contexts,
        "decode_tokens": args.decode_tokens,
        "runs": args.runs,
        "log": str(log_path),
    }

    with log_path.open("w", encoding="utf-8") as log:
        log.write(json.dumps({k: v for k, v in summary.items() if k != "models"}, indent=2) + "\n")
        for model in args.models:
            command = [sys.executable, str(launcher_path), "--model", model,
                       "--max-contexts", args.max_contexts,
                       "--used-contexts", args.used_contexts,
                       "--decode-tokens", str(args.decode_tokens),
                       "--runs", str(args.runs), "--prompt", args.prompt,
                       "--port", str(args.port), "--threads", str(args.threads),
                       "--timeout", str(args.timeout), "--output-dir", str(output)]
            if sys.platform == "win32":
                command += ["--backend", args.backend]
            if args.fail_fast:
                command.append("--fail-fast")
            model_started = time.time()
            code = tee_process(command, log)
            summary["models"].append({
                "model": model,
                "exit_code": code,
                "seconds": round(time.time() - model_started, 1),
            })
            summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
            if code and args.fail_fast:
                break

    summary["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    summary["seconds"] = round(time.time() - started, 1)
    summary["success"] = all(row["exit_code"] == 0 for row in summary["models"])
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nCombined log: {log_path}\nRun summary:  {summary_path}")
    raise SystemExit(0 if summary["success"] else 1)


if __name__ == "__main__":
    main()
