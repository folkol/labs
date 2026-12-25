# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Run the Windows low/high eval on Linux using the existing GGUFs.

    uv run e2e-linux.py [--prepare-only | --list-models | --serve MODEL]

Benchmark mode regenerates config-linux.yaml from config.yaml and writes
separate Linux results and reports for each profile. Serve mode starts only
the selected model. Neither mode downloads model weights.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path, PureWindowsPath

try:
    import yaml
except ImportError:
    raise SystemExit("missing 'yaml' — run with: uv run e2e-linux.py") from None

import e2e

HERE = e2e.HERE
SRC_CFG = HERE / "config.yaml"
CFG = HERE / "config-linux.yaml"
BIN = HERE / ".bin" / "linux"
log = e2e.log


def cuda_version():
    smi = subprocess.check_output(["nvidia-smi"], text=True, timeout=15)
    match = re.search(r"CUDA Version:\s*(\d+)\.(\d+)", smi)
    if not match:
        raise SystemExit("Could not detect the NVIDIA driver's supported CUDA version")
    return tuple(map(int, match.groups()))


def cuda_asset(release, maximum):
    builds = []
    for asset in release["assets"]:
        name = asset["name"]
        match = re.search(r"-bin-ubuntu-cuda-(\d+)\.(\d+)-x64\.tar\.gz$", name)
        if match and not name.startswith("cudart-"):
            version = tuple(map(int, match.groups()))
            if version <= maximum:
                builds.append((version, asset))
    return max(builds, key=lambda build: build[0])[1] if builds else None


def has_cuda(exe):
    # The release's runtime archive extracts into a sibling of the server directory.
    runtime = sorted(exe.parent.parent.glob("cudart-*/libcudart.so.*"))
    runtime += sorted((HERE / ".bin" / "cuda13").rglob("libcudart.so.13"))
    env = os.environ.copy()
    paths = dict.fromkeys(str(lib.parent.resolve()) for lib in runtime)
    if paths:
        old = env.get("LD_LIBRARY_PATH")
        env["LD_LIBRARY_PATH"] = os.pathsep.join([*paths, *([old] if old else [])])
    try:
        proc = subprocess.run([str(exe), "--list-devices"], capture_output=True, text=True,
                              timeout=15, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return False
    device = re.search(r"(?m)^\s*(CUDA\d+:.*)$", proc.stdout + proc.stderr)
    if proc.returncode != 0 or not device:
        return False
    if paths:
        os.environ["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH"]
    log(f"  {device[1]}")
    return True


def step_llama(minimum, maximum_cuda):
    from e2e import cuda_runtime_asset, download_bundle, llama_meets_build, release_meets_build

    for exe in BIN.rglob("llama-server"):
        if exe.is_file() and llama_meets_build(exe, minimum) and has_cuda(exe):
            log(f"llama.cpp present: {exe}")
            return exe
    found = shutil.which("llama-server")
    if found and not found.endswith(".exe") and llama_meets_build(found, minimum) and has_cuda(Path(found)):
        log(f"llama-server on PATH: {found}")
        return Path(found)
    log("fetching latest llama.cpp (Ubuntu CUDA build)")
    req = urllib.request.Request(
        "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15",
        headers={"User-Agent": "eval-e2e"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        releases = json.load(r)
    for rel in releases:
        if not release_meets_build(rel["tag_name"], minimum):
            continue
        asset = cuda_asset(rel, maximum_cuda)
        if asset:
            break
    else:
        major, minor = maximum_cuda
        raise SystemExit(f"no Ubuntu CUDA build >= b{minimum} for CUDA <= {major}.{minor} found")
    log(f"  {rel['tag_name']} -> {asset['name']}")
    dest = BIN / rel["tag_name"] / asset["name"].removesuffix(".tar.gz")
    dest.mkdir(parents=True, exist_ok=True)
    for bundle in (cuda_runtime_asset(rel, asset), asset):
        if bundle is None:
            continue
        archive = dest / bundle["name"]
        download_bundle(bundle, archive)
        with tarfile.open(archive) as tar:
            try:
                tar.extractall(dest, filter="data")
            except TypeError:
                tar.extractall(dest)
        archive.unlink()
    exe = next((p for p in dest.rglob("llama-server") if p.is_file()), None)
    if not exe:
        raise SystemExit(f"llama-server not found under {dest}")
    exe.chmod(exe.stat().st_mode | 0o755)
    if not llama_meets_build(exe, minimum) or not has_cuda(exe):
        raise SystemExit(f"{exe} did not report the required build and a CUDA device")
    log(f"  llama-server: {exe}")
    return exe


def windows_disks(*, mount_missing=False):
    """Return NTFS data mounts, optionally mounting missing ones read-only."""
    def disks():
        out = subprocess.check_output(
            ["lsblk", "-J", "-l", "-o", "NAME,FSTYPE,MOUNTPOINT,PARTTYPE"], text=True)
        recovery = "de94bba4-06d1-4d40-a16a-bfd50179d6ac"
        return [d for d in json.loads(out)["blockdevices"]
                if d["fstype"] == "ntfs" and d["parttype"] != recovery]

    if mount_missing and shutil.which("udisksctl"):
        for disk in disks():
            if not disk["mountpoint"]:
                subprocess.run(["udisksctl", "mount", "-b", f"/dev/{disk['name']}",
                                "-o", "ro", "--no-user-interaction"], check=False)
    return [Path(d["mountpoint"]) for d in disks() if d["mountpoint"]]


def resolve_models(cfg, disks, *, mount_missing=None):
    """Use the exact weights named by Windows config, not alternative quants."""
    def find(gguf):
        win = PureWindowsPath(gguf)
        candidates = []
        if win.drive and win.root:
            candidates = [disk.joinpath(*win.parts[1:]) for disk in disks]
        elif gguf:
            if not Path(gguf).is_absolute():
                candidates = [proj.joinpath(*win.parts) for disk in disks
                              for proj in disk.glob("Users/*/code/labs/local-llms/local-models-eval")]
            candidates.append(HERE / gguf)
        return next((p for p in candidates if p.is_file()), None)

    for model in cfg["models"]:
        gguf = model.get("gguf") or ""
        path = find(gguf)
        if path is None and gguf and mount_missing:
            disks = mount_missing()
            mount_missing = None
            path = find(gguf)
        if path is None:
            raise SystemExit(f"{model['name']}: cannot find {gguf or 'a configured GGUF'}. "
                             "Mount the Windows drives and check config.yaml; no weights were downloaded.")
        model["gguf"] = str(path.resolve())
        model.pop("base_url", None)
        model.pop("id", None)
        log(f"{model['name']}: {path} ({path.stat().st_size/1e9:.1f} GB)")


def main(*, prepare_only=False, list_models=False, serve=None, ctx=None, port=8090, alias=None, force=False):
    cfg = yaml.safe_load(SRC_CFG.read_text(encoding="utf-8"))
    if list_models:
        for model in cfg["models"]:
            print(model["name"])
        return
    if sys.platform != "linux":
        raise SystemExit("This is the Linux variant; on Windows use: uv run e2e.py")
    if serve is not None:
        selected = next((model for model in cfg["models"] if model["name"] == serve), None)
        if selected is None:
            raise SystemExit(f"Unknown model {serve!r}; use --list-models to see configured names.")
        cfg["models"] = [selected]
    docker = None if prepare_only or serve is not None else e2e.require_coding_sandbox()
    if shutil.which("nvidia-smi") is None:
        raise SystemExit("nvidia-smi is not on PATH. The 5090 driver is not available in this boot.")
    resolve_models(cfg, windows_disks(), mount_missing=lambda: windows_disks(mount_missing=True))
    server = cfg.get("server", {})
    exe = step_llama(server.get("min_llama_build", 0), cuda_version())
    if serve is not None:
        context = server.get("ctx", 16384) if ctx is None else ctx
        log(f"serving {alias or serve} at http://127.0.0.1:{port}/v1")
        os.execv(exe, [str(exe), "-m", selected["gguf"], "--alias", alias or serve,
                       "--jinja", "-ngl", "99", "-c", str(context),
                       "--host", "127.0.0.1", "--port", str(port)])
        return

    judge_model = cfg["judge"]["model"]
    tags = {t.get("name") for t in e2e.ollama_tags(cfg)}
    ollama = judge_model in tags
    if not ollama:
        qwen = next(m for m in cfg["models"] if m["name"] == "qwen3.8-27b")
        cfg.pop("ollama", None)
        cfg["judge"] = {"base_url": "http://127.0.0.1:8099/v1", "gguf": qwen["gguf"]}
        log(f"judge: llama-server on the qwen GGUF (no {judge_model} in local Ollama)")
    CFG.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding="utf-8")
    if prepare_only:
        log(f"ready: {CFG.name} and CUDA-enabled llama-server; no benchmarks run")
        return

    backend = "Ollama" if ollama else "llama-server"
    e2e.run_pipeline(cfg, exe, config_path=CFG, judge_in_ollama=ollama, docker=docker, output_tag="linux", force=force,
                     report_note_template="Linux run, {effort} profile; judge: qwen3.8 via " + backend)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Benchmark or serve local models on Linux")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true",
                      help="resolve weights, verify CUDA, and write config without running benchmarks")
    mode.add_argument("--list-models", action="store_true", help="list model names from config.yaml")
    mode.add_argument("--serve", metavar="MODEL", help="serve one configured model without running benchmarks")
    parser.add_argument("--force", action="store_true", help="rerun benchmarks instead of using cached results")
    parser.add_argument("--ctx", type=int, help="serve context size (default: server.ctx from config.yaml)")
    parser.add_argument("--port", type=int, default=8090, help="serve port (default: 8090)")
    parser.add_argument("--alias", help="serve API model alias (default: configured model name)")
    main(**vars(parser.parse_args()))
