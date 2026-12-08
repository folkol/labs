# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Run the Windows low/high eval on Linux using the existing GGUFs.

    uv run e2e-linux.py

Regenerates config-linux.yaml from config.yaml and writes separate Linux
results and reports for each profile. Never downloads model weights.
"""
import json
import os
import subprocess
import sys
import tarfile
import time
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
# Match the Windows run's llama.cpp build (older builds cannot load Qwen4).
LLAMA_TAG = "b13056"
BIN = HERE / ".bin" / "linux" / LLAMA_TAG
log = e2e.log


def step_llama():
    exe = next((p for p in BIN.rglob("llama-server") if p.is_file()), None)
    if exe:
        log(f"llama.cpp present: {exe}")
        return exe
    asset = f"llama-{LLAMA_TAG}-bin-ubuntu-cuda-13.5-x64.tar.gz"
    url = f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/{asset}"
    log(f"fetching {asset}")
    BIN.mkdir(parents=True, exist_ok=True)
    archive = BIN / "llama.tar.gz"
    with urllib.request.urlopen(url, timeout=60) as r, open(archive, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            print(f"\r    {done/1e6:.0f}/{total/1e6:.0f} MB", end="", flush=True)
    print()
    log("extracting")
    with tarfile.open(archive) as tar:
        try:
            tar.extractall(BIN, filter="data")
        except TypeError:
            tar.extractall(BIN)
    archive.unlink()
    exe = next((p for p in BIN.rglob("llama-server") if p.is_file() and not p.name.endswith(".exe")), None)
    if not exe:
        raise SystemExit(f"llama-server not found under {BIN}")
    exe.chmod(exe.stat().st_mode | 0o755)
    log(f"  llama-server: {exe}")
    return exe


def step_cuda_libs():
    """The llama.cpp CUDA build needs CUDA 13 runtime libs; without them it silently runs on CPU."""
    target = HERE / ".bin" / "cuda13"
    lib = next(target.rglob("libcudart.so.13"), None) if target.exists() else None
    if not lib and subprocess.run("ldconfig -p | grep -q libcudart.so.13", shell=True).returncode != 0:
        log("installing CUDA 13 runtime + cuBLAS (pip wheels) into .bin/cuda13")
        subprocess.run(["uv", "pip", "install", "--target", str(target),
                        "nvidia-cuda-runtime", "nvidia-cublas"], check=True)
        lib = next(target.rglob("libcudart.so.13"), None)
    if lib:
        os.environ["LD_LIBRARY_PATH"] = os.pathsep.join(
            [str(lib.parent), os.environ.get("LD_LIBRARY_PATH", "")]).rstrip(os.pathsep)
        log(f"CUDA libs: {lib.parent}")


def mount_windows_disks():
    """Mount unmounted NTFS partitions read-only and return their mount paths."""
    def disks():
        out = subprocess.check_output(
            ["lsblk", "-J", "-l", "-o", "NAME,FSTYPE,MOUNTPOINT"], text=True)
        return [d for d in json.loads(out)["blockdevices"] if d["fstype"] == "ntfs"]

    for disk in disks():
        if not disk["mountpoint"]:
            subprocess.run(["udisksctl", "mount", "-b", f"/dev/{disk['name']}",
                            "-o", "ro", "--no-user-interaction"], check=False)
    return [Path(d["mountpoint"]) for d in disks() if d["mountpoint"]]


def resolve_models(cfg, disks):
    """Use the exact weights named by Windows config, not alternative quants."""
    for model in cfg["models"]:
        gguf = model.get("gguf") or ""
        win = PureWindowsPath(gguf)
        candidates = []
        if win.drive and win.root:
            candidates = [disk.joinpath(*win.parts[1:]) for disk in disks]
        elif gguf:
            if not Path(gguf).is_absolute():
                candidates = [proj.joinpath(*win.parts) for disk in disks
                              for proj in disk.glob("Users/*/code/labs/local-llms/local-models-eval")]
            candidates.append(HERE / gguf)
        path = next((p for p in candidates if p.is_file()), None)
        if path is None:
            raise SystemExit(f"{model['name']}: cannot find {gguf or 'a configured GGUF'}. "
                             "Mount the Windows drives and check config.yaml; no weights were downloaded.")
        model["gguf"] = str(path.resolve())
        model.pop("base_url", None)
        model.pop("id", None)
        log(f"{model['name']}: {path} ({path.stat().st_size/1e9:.1f} GB)")


def main():
    t0 = time.time()
    if sys.platform != "linux":
        raise SystemExit("This is the Linux variant; on Windows use: uv run e2e.py")
    cfg = yaml.safe_load(SRC_CFG.read_text(encoding="utf-8"))
    resolve_models(cfg, mount_windows_disks())
    exe = step_llama()
    step_cuda_libs()

    judge_model = cfg["judge"]["model"]
    tags = {t.get("name") for t in e2e.ollama_tags(cfg)}
    ollama = judge_model in tags
    if not ollama:
        qwen = next(m for m in cfg["models"] if m["name"] == "qwen3.8-27b")
        cfg.pop("ollama", None)
        cfg["judge"] = {"base_url": "http://127.0.0.1:8099/v1", "gguf": qwen["gguf"]}
        log(f"judge: llama-server on the qwen GGUF (no {judge_model} in local Ollama)")
    CFG.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    common = ["--config", str(CFG), "--llama", str(exe)]
    profiles = {effort: HERE / f"results-linux-{effort}.json" for effort in ("low", "high")}

    def py(*args):
        subprocess.run([sys.executable, "run_eval.py", *common, *args], cwd=HERE, check=True)

    for effort, results in profiles.items():
        log(f"phase 1 [{effort}]: speed + local tasks (all candidates)")
        py("--no-judge", "--effort-profile", effort, "--out", str(results))

    proc = None if ollama else e2e.step_judge(cfg, exe)
    try:
        for effort, results in profiles.items():
            log(f"phase 2 [{effort}]: judging rubric tasks (judge in VRAM alone)")
            py("--judge-only", "--out", str(results))
    finally:
        if proc:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()

    log("phase 3: IFEval, GSM8K, HumanEval (20 samples each, shared by both profiles)")
    from external_evals import run_external
    external_args = [*common, "--logs", str(HERE / "external_logs_linux")]
    for results in profiles.values():
        external_args.extend(["--out", str(results)])
    run_external(external_args)

    for effort, results in profiles.items():
        report = HERE / f"REPORT-linux-{effort}.md"
        log(f"writing {report.name}")
        note = f"Linux run, {effort} profile; judge: qwen3.8 via {'Ollama' if ollama else 'llama-server'}"
        subprocess.run([sys.executable, str(HERE / "report.py"), "--results", str(results),
                        "--out", str(report), "--note", note], cwd=HERE, check=True)
    log(f"done in {(time.time()-t0)/60:.0f} min — see REPORT-linux-low.md and REPORT-linux-high.md")


if __name__ == "__main__":
    main()
