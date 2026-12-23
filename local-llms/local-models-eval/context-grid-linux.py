# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Linux launcher for context_grid.py using e2e-linux model resolution."""
import argparse
import importlib.util
import os
import sys
from pathlib import Path

import yaml

import context_grid

spec = importlib.util.spec_from_file_location("e2e_linux", Path(__file__).with_name("e2e-linux.py"))
linux = importlib.util.module_from_spec(spec)
spec.loader.exec_module(linux)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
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

    if sys.platform != "linux":
        raise SystemExit("Use context-grid-windows.py on Windows")
    cfg = yaml.safe_load(linux.SRC_CFG.read_text(encoding="utf-8"))
    selected = next((m for m in cfg["models"] if m["name"] == args.model), None)
    if selected is None:
        raise SystemExit(f"unknown model {args.model!r}")
    cfg["models"] = [selected]
    linux.resolve_models(cfg, linux.windows_disks(),
                         mount_missing=lambda: linux.windows_disks(mount_missing=True))
    linux.CFG.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    exe = linux.step_llama(cfg.get("server", {}).get("min_llama_build", 0), linux.cuda_version())
    command = [sys.executable, str(Path(__file__).with_name("context_grid.py")),
               "--backend", "llama", "--model", args.model,
               "--config", str(linux.CFG), "--llama-server", str(exe),
               "--max-contexts", args.max_contexts, "--used-contexts", args.used_contexts,
               "--decode-tokens", str(args.decode_tokens), "--runs", str(args.runs),
               "--prompt", args.prompt, "--port", str(args.port), "--threads", str(args.threads),
               "--timeout", str(args.timeout), "--output-dir", args.output_dir]
    if args.fail_fast:
        command.append("--fail-fast")
    os.execv(sys.executable, command)


if __name__ == "__main__":
    main()
