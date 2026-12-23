# /// script
# requires-python = ">=3.10"
# dependencies = ["huggingface_hub", "requests", "pyyaml"]
# ///
"""End-to-end eval: deps -> llama.cpp -> model weights -> run -> judge -> external -> report.

Usage:  uv run e2e.py [--download-only]  (deps auto-installed by uv)
Requires: Python 3.10+, NVIDIA GPU + CUDA 12 runtime.
Weights are taken from Ollama or the Hugging Face hub cache. A download
happens only when neither already has the file, and it lands in the hub
cache rather than models/.
"""
import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("missing 'yaml' — run with: uv run e2e.py") from None

HERE = Path(__file__).resolve().parent
CFG = HERE / "config.yaml"
BIN = HERE / ".bin"
MODELS = HERE / "models"
LOGS = HERE / "logs"


def log(msg):
    print(f"\n[e2e] {msg}", flush=True)


def step_deps():
    missing = [pkg for mod, pkg in (("huggingface_hub", "huggingface_hub"),
                                    ("requests", "requests"), ("yaml", "pyyaml"))
               if __import__("importlib").util.find_spec(mod) is None]
    if missing:
        raise SystemExit(f"missing {missing} — run with: uv run e2e.py")


def llama_meets_build(exe, minimum):
    if not minimum:
        return True
    try:
        proc = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    version = proc.stdout + proc.stderr
    build = re.search(r"\bbuild (\d+)\b|\bversion:\s*(\d+)\s*\(", version)
    return proc.returncode == 0 and bool(build and int(build[1] or build[2]) >= minimum)


def release_meets_build(tag, minimum):
    return not minimum or (tag.startswith("b") and tag[1:].isdigit() and int(tag[1:]) >= minimum)


def cuda_runtime_asset(release, binary_asset):
    suffix = "-bin-" + binary_asset["name"].split("-bin-", 1)[1]
    return next((a for a in release["assets"]
                 if a["name"].startswith("cudart-") and a["name"].endswith(suffix)), None)


def download_bundle(asset, path):
    url = asset["browser_download_url"]
    log(f"downloading: {url}")
    with urllib.request.urlopen(url, timeout=60) as response, path.open("wb") as target:
        shutil.copyfileobj(response, target, length=1 << 20)


def step_llama(minimum=0):
    for exe in BIN.rglob("llama-server.exe"):
        if exe.is_file() and llama_meets_build(exe, minimum):
            log(f"llama.cpp present: {exe}")
            return exe
    found = shutil.which("llama-server")
    if found and llama_meets_build(found, minimum):
        log(f"llama-server on PATH: {found}")
        return Path(found)
    log("fetching latest llama.cpp (Windows CUDA build, from nightly releases)")
    req = urllib.request.Request(
        "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15",
        headers={"User-Agent": "eval-e2e"})
    with urllib.request.urlopen(req, timeout=30) as r:
        releases = json.load(r)
    # Select an x64 server build before its separate CUDA runtime archive.
    for rel in releases:
        if not release_meets_build(rel["tag_name"], minimum):
            continue
        x64 = [a for a in rel["assets"]
               if "bin-win-cuda" in a["name"] and a["name"].endswith("-x64.zip")]
        if not x64:
            continue
        def key(a):
            # self-contained build (no local CUDA toolkit needed), newest CUDA
            # (Blackwell needs >= 12.8). cudart- prefix = requires toolkit, avoid.
            v = re.search(r"cuda-(\d+)\.(\d+)", a["name"])
            return (0 if a["name"].startswith("cudart-") else 1,
                    (int(v.group(1)), int(v.group(2))) if v else (0, 0))
        x64.sort(key=key)
        asset = x64[-1]
        break
    else:
        raise SystemExit(f"no Windows CUDA build >= b{minimum} found in recent llama.cpp releases")
    log(f"  {rel['tag_name']} -> {asset['name']}")
    url = asset["browser_download_url"]
    log(f"downloading: {url}")
    BIN.mkdir(exist_ok=True)
    z = BIN / "llama.zip"
    with urllib.request.urlopen(url, timeout=60) as r, open(z, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            print(f"\r    {done/1e6:.0f}/{total/1e6:.0f} MB", end="", flush=True)
    print()
    log("extracting")
    dest = BIN / rel["tag_name"]
    with zipfile.ZipFile(z) as archive:
        archive.extractall(dest)
    z.unlink()
    runtime = cuda_runtime_asset(rel, asset)
    if runtime:
        z = dest / runtime["name"]
        download_bundle(runtime, z)
        with zipfile.ZipFile(z) as archive:
            archive.extractall(dest)
        z.unlink()
    exe = next(dest.rglob("llama-server.exe"), None)
    if not exe:
        raise SystemExit(f"llama-server.exe not found under {dest}")
    log(f"  llama-server: {exe.relative_to(HERE)}")
    return exe


def gguf_ref(path):
    """Path for config.yaml. Absolute when the file lives outside this checkout."""
    path = path.resolve()
    try:
        return path.relative_to(HERE).as_posix()
    except ValueError:
        return path.as_posix()


def ollama_api_base(cfg):
    base = ((cfg.get("ollama") or {}).get("base_url") or "").rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3]
    return base


def ollama_tags(cfg):
    base = ollama_api_base(cfg)
    if not base:
        return []
    try:
        with urllib.request.urlopen(base + "/api/tags", timeout=5) as r:
            return json.load(r).get("models") or []
    except Exception:
        return []


def ollama_weight(name):
    """Largest GGUF blob behind an Ollama tag. Ollama stores the file once."""
    r = subprocess.run(["ollama", "show", name, "--modelfile"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    files = []
    for line in r.stdout.splitlines():
        if not line.startswith("FROM "):
            continue
        p = Path(line[5:].strip())
        if p.is_file():
            files.append(p)
    return max(files, key=lambda p: p.stat().st_size) if files else None


def matching_ollama_tags(m, tags):
    repo = (m.get("repo") or "").lower()
    inc = m.get("include") or "*"
    hits = []
    for t in tags:
        name = t.get("name") or ""
        leaf = name.split("/")[-1].split(":")[0]
        wanted = m.get("ollama_name")
        if wanted and (name == wanted or name.startswith(wanted + ":")):
            hits.append(name)
        elif leaf == m["name"]:
            hits.append(name)
        elif repo and repo in name.lower() and fnmatch.fnmatch(name, inc):
            hits.append(name)
    return hits


def llama_cpp_cached(m):
    """A GGUF llama-server already downloaded into its own cache, if any."""
    inc = m.get("include") or "*"
    repo = (m.get("repo") or "").lower()
    roots = []
    if os.environ.get("LLAMA_CACHE"):
        roots.append(Path(os.environ["LLAMA_CACHE"]))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(Path(local) / "llama.cpp")
    roots.append(Path.home() / ".cache" / "llama.cpp")
    found = []
    for root in roots:
        if not root.is_dir():
            continue
        for p in root.rglob("*.gguf"):
            if not fnmatch.fnmatch(p.name, inc):
                continue
            if repo and repo not in p.as_posix().lower():
                continue
            found.append(p)
    return max(found, key=lambda p: p.stat().st_size) if found else None


def hf_cached_or_download(m):
    """Hugging Face hub cache. Download there only when the file is not cached."""
    from huggingface_hub import snapshot_download
    log(f"resolving {m['repo']} ({m['include']}) from the Hugging Face cache")
    snap = Path(snapshot_download(repo_id=m["repo"], allow_patterns=[m["include"]]))
    files = list(snap.glob("*.gguf"))
    return max(files, key=lambda p: p.stat().st_size) if files else None


def resolve_gguf(m, cfg):
    """Find a GGUF without copying it into models/."""
    if m.get("gguf"):
        configured = HERE / m["gguf"]
        if configured.is_file():
            return configured, "configured path"
    local = list((MODELS / m["name"]).glob("*.gguf"))
    if local:
        return max(local, key=lambda p: p.stat().st_size), "project models/"
    for name in matching_ollama_tags(m, ollama_tags(cfg)):
        weight = ollama_weight(name)
        if weight:
            return weight, f"Ollama ({name})"
    cached = llama_cpp_cached(m)
    if cached:
        return cached, "llama.cpp cache"
    if m.get("repo"):
        got = hf_cached_or_download(m)
        if got:
            return got, "Hugging Face cache"
    return None, ""


def step_models(cfg):
    for m in cfg["models"]:
        if m.get("ollama_name") and m.get("runner") != "llama_server":
            log(f"{m['name']}: using Ollama's {m['ollama_name']} — no download")
            continue
        path, where = resolve_gguf(m, cfg)
        if not path:
            raise SystemExit(f"no gguf for {m['name']} — not in Ollama, the llama.cpp cache, or the Hugging Face cache")
        m["gguf"] = gguf_ref(path)
        log(f"{m['name']}: {path.name} ({path.stat().st_size/1e9:.1f} GB) from {where}")
    # judge gguf: explicit, or default to the baseline when that baseline has a file
    j = cfg.get("judge") or {}
    jg = Path(j.get("gguf") or "")
    if jg and not jg.is_absolute():
        jg = HERE / jg
    if not jg or not jg.exists():
        base = next((x for x in cfg["models"] if x["name"] == "qwen3.8-27b"), None)
        if base and base.get("gguf"):
            j["gguf"] = base["gguf"]
        elif not re.match(r"https?://(?!127\.0\.0\.1|localhost)", j.get("base_url", "")) and not j.get("model"):
            raise SystemExit("no local judge gguf and judge.base_url isn't a remote API — set one in config.yaml")
    cfg["judge"] = j
    CFG.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    log(f"config.yaml updated with resolved gguf paths")


def step_ollama(cfg):
    """Point each model at Ollama: reuse existing models, import GGUFs otherwise."""
    base = (cfg.get("ollama") or {}).get("base_url", "").rstrip("/")
    if not base:
        return
    try:
        with urllib.request.urlopen(base + "/models", timeout=5) as r:
            tags = json.load(r)["data"]
    except Exception as e:
        raise SystemExit(f"Ollama not reachable at {base}: {e}\n"
                         "Start Ollama (open the app or run 'ollama serve') and retry.")
    have = {t["id"].split(":")[0] for t in tags}
    for m in cfg["models"]:
        if m.get("runner") == "llama_server":
            m.pop("base_url", None)
            m.pop("id", None)
            log(f"{m['name']}: llama-server runner — skipping Ollama")
            continue
        if m.get("ollama_name"):
            m["base_url"], m["id"] = base, m["ollama_name"]
            continue
        if m["name"] in have:
            m["base_url"] = base
            m["id"] = next(t["id"] for t in tags if t["id"].split(":")[0] == m["name"])
            log(f"{m['name']}: already in Ollama ({m['id']})")
            continue
        gguf = (HERE / m["gguf"]).resolve()
        mf = HERE / "Modelfile"
        mf.write_text(f"FROM {gguf}\n", encoding="utf-8")
        log(f"importing {m['name']} into Ollama from {gguf.name}")
        subprocess.run(["ollama", "create", m["name"], "--file", str(mf)], check=True)
        mf.unlink()
        m["base_url"], m["id"] = base, m["name"]
    # judge: local Ollama model needs no separate judge server
    j = cfg.get("judge") or {}
    if re.match(r"https?://(?:127\.0\.0\.1|localhost)", j.get("base_url", "")) and j.get("model"):
        log(f"judge: Ollama {j['model']}")
    cfg["ollama"] = {"base_url": base}
    CFG.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")


def wait_ready(base_url, proc, what):
    for _ in range(120):
        try:
            with urllib.request.urlopen(base_url + "/models", timeout=1) as r:
                if r.status == 200:
                    return
        except Exception:
            pass
        if proc.poll() is not None:
            raise SystemExit(f"{what} died on startup — see {LOGS}/{what}.log")
        time.sleep(1)
    raise SystemExit(f"{what} did not become ready — see {LOGS}/{what}.log")


def step_judge(cfg, exe):
    """Start local judge if base_url is localhost; returns proc or None."""
    j = cfg["judge"]
    m = re.match(r"https?://(?:127\.0\.0\.1|localhost):(\d+)", j.get("base_url", ""))
    if not m:
        log("judge is a remote API — skipping local judge server")
        return None
    gguf = Path(j.get("gguf", ""))
    if not gguf.is_absolute():
        gguf = HERE / gguf
    if not gguf.exists():
        raise SystemExit(f"judge gguf missing: {gguf}")
    port = m.group(1)
    LOGS.mkdir(exist_ok=True)
    logf = open(LOGS / "judge.log", "ab")
    log(f"starting judge: {gguf.name} on port {port}")
    proc = subprocess.Popen(
        [str(exe), "-m", str(gguf), "-ngl", "99", "-c", "8192",
         "--port", port, "--no-webui"],
        stdout=logf, stderr=subprocess.STDOUT,
    )
    wait_ready(j["base_url"].rstrip("/"), proc, "judge")
    return proc


def run_pipeline(cfg, exe, *, config_path, judge_in_ollama, output_tag="", report_note_template=None):
    """Run the same profiles, judge pass, external benchmarks and reports on either OS."""
    t0 = time.time()
    common = ["--config", str(config_path), "--llama", str(exe)]
    suffix = f"-{output_tag}" if output_tag else ""
    profiles = {effort: HERE / f"results{suffix}-{effort}.json" for effort in ("low", "high")}

    def py(*args):
        subprocess.run([sys.executable, "run_eval.py", *common, *args], cwd=HERE, check=True)

    for effort, results in profiles.items():
        log(f"phase 1 [{effort}]: speed + local tasks (all candidates)")
        py("--no-judge", "--effort-profile", effort, "--out", str(results))

    proc = None if judge_in_ollama else step_judge(cfg, exe)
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
    external_args = common.copy()
    if output_tag:
        external_args.extend(["--logs", str(HERE / f"external_logs_{output_tag}")])
    for results in profiles.values():
        external_args.extend(["--out", str(results)])
    run_external(external_args)

    reports = []
    for effort, results in profiles.items():
        report = HERE / f"REPORT{suffix}-{effort}.md"
        reports.append(report.name)
        log(f"writing {report.name}")
        cmd = [sys.executable, str(HERE / "report.py"), "--results", str(results), "--out", str(report)]
        if report_note_template:
            cmd.extend(["--note", report_note_template.format(effort=effort)])
        subprocess.run(cmd, cwd=HERE, check=True)

    log(f"done in {(time.time()-t0)/60:.0f} min — see {' and '.join(reports)}")


def main(*, download_only=False):
    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    step_deps()
    step_models(cfg)
    if download_only:
        log("model weights ready; no servers started or benchmarks run")
        return
    # The judge stays on Ollama. Every candidate is llama-server, so the
    # binary is required either way.
    exe = step_llama(cfg.get("server", {}).get("min_llama_build", 0))
    ollama = bool((cfg.get("ollama") or {}).get("base_url"))
    if ollama:
        step_ollama(cfg)
    else:
        cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    run_pipeline(cfg, exe, config_path=CFG, judge_in_ollama=ollama)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the local model benchmark")
    parser.add_argument("--download-only", action="store_true",
                        help="resolve and cache model weights without starting servers or running evaluations")
    main(download_only=parser.parse_args().download_only)
