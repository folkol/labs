"""Shared, incremental benchmark workflow for the Windows and Linux adapters."""
import csv
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PROFILES = ("low", "high")
CODING_TASKS = ("humaneval", "mbpp")
EXTERNAL_TASKS = ("ifeval", "gsm8k", *CODING_TASKS)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def file_identity(path, root):
    if not path:
        return None
    path = (root / path).resolve()
    try:
        stat = path.stat()
    except OSError:
        return str(path)
    return str(path), stat.st_size, stat.st_mtime_ns


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        temp = Path(stream.name)
        json.dump(value, stream, indent=2)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def probe(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


class Workflow:
    def __init__(self, root, cfg, config_path, exe, tag, *, force, log, ollama_tags, ollama_url):
        self.root = root
        self.cfg = cfg
        self.config_path = config_path
        self.exe = str(exe)
        self.force = force
        self.log = log
        self.models = cfg["models"]
        self.tag = tag
        self.suffix = "-linux" if tag == "linux" else ""
        self.cache = root / ".eval-cache" / tag
        self.cache.mkdir(parents=True, exist_ok=True)
        self.ollama_url = ollama_url
        self.ollama_tags = ollama_tags
        self.machine = (platform.platform(), sys.version,
                        probe(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"]),
                        file_identity(exe, root))
        self.common_args = ["--config", str(config_path), "--llama", self.exe]

    def run(self, *args):
        subprocess.run(args, cwd=self.root, check=True)

    def ollama_digest(self, name):
        if not name:
            return None
        tag = self.ollama_tags.get(name) or self.ollama_tags.get(f"{name}:latest")
        return tag and tag.get("digest")

    def model_identity(self, model):
        name = model.get("id") or model.get("ollama_name") or model["name"]
        return (model, file_identity(model.get("gguf"), self.root),
                self.ollama_digest(name) if model.get("runner") == "ollama" or model.get("base_url") else None)

    def location(self, stage, inputs, scripts):
        code = {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest() for name in scripts}
        return self.cache / stage / digest((self.machine, inputs, code))

    def cached(self, path):
        if not self.force and path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        return None

    def local(self, effort):
        settings = {k: v for k, v in self.cfg.items() if k not in ("models", "judge")}
        rows = []
        for model in self.models:
            name = model["name"]
            path = self.location("local", (effort, settings, self.model_identity(model)),
                                 ("run_eval.py", "tasks.py", "gpu_watch.py", "official_server.py")) / "scores.json"
            row = self.cached(path)
            if row is None:
                self.log(f"local [{effort}]: {name}")
                with tempfile.TemporaryDirectory(dir=self.cache) as work:
                    output = Path(work) / "local.json"
                    self.run(sys.executable, "run_eval.py", *self.common_args, "--models", name,
                             "--no-judge", "--effort-profile", effort, "--out", str(output))
                    row, = json.loads(output.read_text(encoding="utf-8"))
                write_json(path, row)
            else:
                self.log(f"cached local [{effort}]: {name}")
            rows.append(row)
        return rows

    def judge(self, profiles, start_judge):
        judge = self.cfg["judge"]
        identity = (judge, file_identity(judge.get("gguf"), self.root), self.ollama_digest(judge.get("model")))
        pending = []
        for effort, rows in profiles.items():
            for i, row in enumerate(rows):
                path = self.location("judge", (identity, row), ("run_eval.py", "tasks.py")) / "scores.json"
                cached = self.cached(path)
                if cached is None:
                    pending.append((rows, i, path))
                else:
                    rows[i] = cached
                    self.log(f"cached judge [{effort}]: {row['name']}")
        if not pending:
            return
        self.log(f"judging {len(pending)} model/profile results")
        proc = start_judge()
        try:
            with tempfile.TemporaryDirectory(dir=self.cache) as work:
                output = Path(work) / "judge.json"
                write_json(output, [rows[i] for rows, i, _ in pending])
                self.run(sys.executable, "run_eval.py", *self.common_args, "--judge-only", "--out", str(output))
                judged = json.loads(output.read_text(encoding="utf-8"))
            for (rows, i, path), row in zip(pending, judged, strict=True):
                rows[i] = row
                if not any(t.get("score") is None and t.get("response") for t in row["tasks"].values()):
                    write_json(path, row)
        finally:
            if proc:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

    def external(self, effort, runner, *, docker):
        opts = ["--sandbox", "docker", "--mbpp"]
        if effort != "none":
            opts += ["--reasoning-effort", effort]
        results = {}
        pending = {}
        for model in self.models:
            name = model["name"]
            inputs = (effort, EXTERNAL_TASKS, docker, self.cfg.get("server"), self.cfg.get("ollama"), self.model_identity(model))
            path = self.location("external", inputs, ("external_evals.py", "gpu_watch.py", "official_server.py")) / "scores.json"
            row = self.cached(path)
            if row is None:
                pending[name] = path
            else:
                results[name] = row
                self.log(f"cached external [{effort}]: {name}")
        if not pending:
            return results
        self.log(f"external [{effort}]: {', '.join(pending)}")
        logs = self.root / "external_logs" / f"e2e-{self.tag}" / effort
        with tempfile.TemporaryDirectory(dir=self.cache) as work:
            output = Path(work) / "external.json"
            write_json(output, [{"name": name} for name in pending])
            try:
                runner([*self.common_args, *opts, "--logs", str(logs), "--out", str(output), "--models", *pending])
            except subprocess.CalledProcessError as exc:
                raise SystemExit(f"External benchmarks [{effort}] exited with code {exc.returncode}. "
                                 f"Check the console error and {logs}; both HumanEval and MBPP require working Docker.") from exc
            finally:
                for row in json.loads(output.read_text(encoding="utf-8")):
                    name = row["name"]
                    results[name] = row
                    model = next(m for m in self.models if m["name"] == name)
                    scores = row.get("tasks", {})
                    unsupported = effort == "none" and not model.get("thinking_off", True)
                    if all(t in scores and (unsupported or scores[t].get("score") is not None)
                           for t in EXTERNAL_TASKS):
                        write_json(pending[name], row)
        for model in self.models:
            if effort == "none" and not model.get("thinking_off", True):
                continue
            name = model["name"]
            scores = results[name].get("tasks", {})
            for task in CODING_TASKS:
                score = scores.get(task, {})
                if score.get("score") is None:
                    detail = (score.get("details") or {}).get("error") or "no score was recorded"
                    raise SystemExit(f"{task} could not complete for {name} [{effort}]: {detail}\n"
                                     f"Check Docker and the Inspect logs in {logs}, then rerun the same command.")
        return results

    def agents(self):
        from agent_eval import evaluate, sandbox_image

        image = sandbox_image()
        scores = {}
        for model in self.models:
            name = model['name']
            inputs = (self.model_identity(model), self.cfg.get('server'), image)
            path = self.location('agents', inputs, ('agent_eval.py', 'external_evals.py')) / 'scores.json'
            result = self.cached(path)
            if result is None:
                self.log(f'agent tests [low]: {name}')
                result = evaluate(model, self.cfg, self.exe, image)
                write_json(path, result)
            else:
                self.log(f'cached agent tests: {name}')
            scores[name] = result
        return scores

    def report(self, effort, rows, off, on, note):
        for row in rows:
            name = row["name"]
            row["tasks"].update(off[name].get("tasks", {}))
            row.setdefault("vram", {}).update(off[name].get("vram", {}))
            row["external_thinking"] = on[name].get("tasks", {})
            row["external_thinking_vram"] = on[name].get("vram", {})
        results = self.root / f"results{self.suffix}-{effort}.json"
        report = self.root / f"REPORT{self.suffix}-{effort}.md"
        write_json(results, rows)
        self.run(sys.executable, str(self.root / "report.py"), "--results", str(results),
                 "--out", str(report), "--note", note,
                 *(["--update-readme"] if self.tag == "windows" and effort == "high" else []))

    def grids(self):
        backends = ["llama"]
        if self.tag == "windows" and self.ollama_url:
            backends.append("ollama")
        for backend in backends:
            self.grid(backend)

    def grid(self, backend):
        from context_grid import DEFAULT_CONTEXTS, DEFAULT_PROMPT

        ollama = backend == "ollama"
        version = probe(["ollama", "--version"]) if ollama else None
        threads = str(self.cfg.get("server", {}).get("threads", 12))
        output = self.root / "context-grid-runs" / self.tag / backend
        output.mkdir(parents=True, exist_ok=True)
        plots = output / "plots"
        plots.mkdir(exist_ok=True)
        # Only publish charts and CSVs from the current configured models.
        for path in [*output.glob("*.csv"), *plots.glob("*-next-turn-grid.png"), *plots.glob("context-grid-*.png")]:
            path.unlink()
        csvs = []
        unloaded = False
        for model in self.models:
            name = model["name"]
            ollama_name = model.get("ollama_name") or name
            tag = self.ollama_digest(ollama_name) if ollama else None
            if ollama and not tag:
                self.log(f"Ollama grid skipped for {name}: local tag {ollama_name!r} is not installed")
                continue
            if not ollama and not model.get("gguf"):
                self.log(f"llama grid skipped for {name}: no GGUF configured")
                continue
            extra = (["--ollama-url", self.ollama_url] if ollama else ["--llama-server", self.exe])
            options = ["--max-contexts", DEFAULT_CONTEXTS, "--used-contexts", DEFAULT_CONTEXTS,
                       "--decode-tokens", "128", "--runs", "1", "--threads", threads, "--prompt", DEFAULT_PROMPT]
            inputs = (backend, self.model_identity(model), tag, version, options, extra)
            cache_dir = self.location("grid", inputs, ("context_grid.py",))
            target = output / f"{re.sub(r'[^a-zA-Z0-9._-]', '_', name)}.csv"
            cached_csv = cache_dir / "grid.csv"
            if not self.force and cached_csv.is_file():
                shutil.copyfile(cached_csv, target)
                self.log(f"cached grid [{backend}]: {name}")
            else:
                if self.ollama_url and not unloaded:
                    from external_evals import unload_ollama
                    unload_ollama(self.cfg)
                    unloaded = True
                self.log(f"grid [{backend}]: {name}")
                cached_csv.unlink(missing_ok=True)
                archive = output / "raw"
                archive.mkdir(exist_ok=True)
                work = tempfile.mkdtemp(prefix=f"{target.stem}-", dir=archive)
                completed = False
                try:
                    self.run(sys.executable, "context_grid.py", "--model", name, "--backend", backend,
                             "--config", str(self.config_path), *options, *extra, "--output-dir", work)
                    completed = True
                except subprocess.CalledProcessError as exc:
                    self.log(f"grid [{backend}] {name} failed (exit {exc.returncode}); see {work}")
                source = next(Path(work).glob("*.csv"), None)
                if source is None:
                    continue
                shutil.copyfile(source, target)
                with target.open(newline="", encoding="utf-8") as handle:
                    recorded = list(csv.DictReader(handle))
                if completed and any(row["status"] == "ok" for row in recorded) and not any(
                        row["status"] == "error" and not re.search(r"out of memory|allocat", row["error"], re.I)
                        for row in recorded):
                    cache_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, cached_csv)
            with target.open(newline="", encoding="utf-8") as handle:
                plottable = any(row["status"] == "ok" for row in csv.DictReader(handle))
            csvs.append(str(target))
            if plottable:
                self.run("uv", "run", "plot-context-grid.py", str(target), "--full-sweep",
                         "--output", str(plots / f"{target.stem}-next-turn-grid.png"))
        if csvs:
            self.run("uv", "run", "plot-context-summary.py", *csvs, "--output-dir", str(plots))
        self.log(f"grid [{backend}] results: {output}")
