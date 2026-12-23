# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Windows launcher for context_grid.py.

Defaults to llama.cpp so maximum allocation and actual prompt fill can be
controlled independently. Pass --backend ollama to test Ollama itself.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

import yaml

import context_grid
import e2e


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--backend", choices=("llama", "ollama"), default="llama")
    parser.add_argument("--llama-server")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--max-contexts", default=context_grid.DEFAULT_CONTEXTS)
    parser.add_argument("--used-contexts", default=context_grid.DEFAULT_CONTEXTS)
    parser.add_argument("--decode-tokens", type=int, default=128)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--prompt", default=context_grid.DEFAULT_PROMPT)
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--output-dir", default="context-grid-results")
    parser.add_argument("--fail-fast", action="store_true")
    args = parser.parse_args()

    if sys.platform != "win32":
        raise SystemExit("Use context-grid-linux.py on Linux")
    cfg = yaml.safe_load(e2e.CFG.read_text(encoding="utf-8"))
    model = next((m for m in cfg["models"] if m["name"] == args.model), None)
    if model is None:
        raise SystemExit(f"unknown model {args.model!r}")
    command = [sys.executable, str(Path(__file__).with_name("context_grid.py")),
               "--backend", args.backend, "--model", args.model,
               "--config", str(e2e.CFG), "--ollama-url", args.ollama_url,
               "--max-contexts", args.max_contexts, "--used-contexts", args.used_contexts,
               "--decode-tokens", str(args.decode_tokens), "--runs", str(args.runs),
               "--prompt", args.prompt, "--port", str(args.port), "--threads", str(args.threads),
               "--timeout", str(args.timeout), "--output-dir", args.output_dir]
    if args.backend == "llama":
        exe = Path(args.llama_server) if args.llama_server else e2e.step_llama(
            cfg.get("server", {}).get("min_llama_build", 0))
        command += ["--llama-server", str(exe)]
    if args.fail_fast:
        command.append("--fail-fast")
    os.execv(sys.executable, command)


if __name__ == "__main__":
    main()
