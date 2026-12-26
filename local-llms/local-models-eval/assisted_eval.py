# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "pyyaml"]
# ///
"""Opt-in, private repository coding benchmark. See ASSISTED-EVAL.md."""

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from collections import Counter
from contextlib import contextmanager
from functools import partial
from pathlib import Path

import requests
import yaml

import external_evals
from assisted_sandbox import changes, docker, workspace
from e2e_workflow import digest, write_json
from external_evals import start_llama, stop_server, unload_ollama

HERE = Path(__file__).resolve().parent
PACK = Path.home() / ".local-coding-eval" / "v1"
SYSTEM = """Solve the requested change in this offline Linux project. Each shell call starts in /work.
Use shell to inspect relevant code, create files and run tests. Use edit for small replacements in existing files.
Read just the relevant parts. Start editing as soon as possible. Make one small change per call, under 100 lines.
Only Python, Rust, TOML, Cargo.lock, C# and csproj source changes are submitted. Preserve existing tests and fixtures.
Preserve unrelated behavior and add a focused test if appropriate. No network. Apply the patch yourself and briefly report what you verified."""
SHELL = {
    "type": "function",
    "function": {
        "name": "shell",
        "description": "Execute a bash command in /work.",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"],
        },
    },
}
EDIT = {
    "type": "function",
    "function": {
        "name": "edit",
        "description": "Replace one unique literal fragment in an existing UTF-8 project file. Use relative paths.",
        "parameters": {
            "type": "object",
            "properties": {k: {"type": "string"} for k in ("path", "old", "new")},
            "required": ["path", "old", "new"],
        },
    },
}
LEVELS = "ABCDF"


def feedback(errors, notes, level):
    if not errors or not 0 <= level < 3:
        raise ValueError("expected failed checks and a correction level")
    items = dict.fromkeys(notes[key][level] for key in sorted(set(errors)))
    return "Please revise the current change. " + " ".join(items)


def run_rounds(state, task, attempt, grade, save):
    """Checkpoint only completed handoffs. Never select a best-of-N solution."""
    while not state.get("outcome"):
        index = len(state["rounds"])
        request = (
            task["prompt"]
            if not index
            else feedback(state["rounds"][-1]["failed"], task["feedback"], index - 1)
        )
        state["messages"].append({"role": "user", "content": request})
        start = time.monotonic()
        patch, reason = attempt(state["messages"])
        errors = grade(patch)
        if set(errors) - task["feedback"].keys():
            raise RuntimeError(f"No feedback mapping for {errors}")
        state["rounds"].append(
            {
                "patch": patch,
                "failed": errors,
                "handoff": reason,
                "seconds": round(time.monotonic() - start, 2),
            }
        )
        if not errors:
            state["outcome"] = LEVELS[index]
        elif index == 3:
            state["outcome"] = "F"
        save(state)
    return state["outcome"]


def compact(messages, budget=60000):
    # Keep whole assistant/tool exchanges and all user feedback. Full history is archived.
    start = len(messages)
    used = 0
    for i in range(len(messages) - 1, 0, -1):
        used += len(json.dumps(messages[i], ensure_ascii=False))
        if used > budget:
            break
        if messages[i]["role"] != "tool":
            start = i
    return [m for m in messages[:start] if m["role"] in ("user", "system")] + messages[
        start:
    ]


def completion(url, model, history):
    for budget in (60000, 30000, 15000):
        response = requests.post(
            url + "/chat/completions",
            json={
                "model": model,
                "messages": compact(history, budget),
                "tools": [SHELL, EDIT],
                "temperature": 0.6,
                "top_p": 0.95,
                "seed": 42,
                "reasoning_effort": "low",
                "max_tokens": 8192,
            },
            timeout=900,
        )
        if response.status_code == 400 and "context" in response.text.lower():
            continue
        response.raise_for_status()
        return response.json()["choices"][0]
    raise RuntimeError("Model context exhausted after compaction")


def work(history, box, url, model, original):
    reason = "turn watchdog"
    truncated = 0
    for _ in range(60):
        choice = completion(url, model, history)
        msg = choice["message"]
        msg = {k: msg[k] for k in ("role", "content", "tool_calls") if k in msg}
        calls = msg.get("tool_calls") or []
        if choice["finish_reason"] == "length":
            truncated += 1
            history.append({"role": "assistant", "content": "[response truncated]"})
            if truncated >= 3:
                reason = "output cap"
                break
            history.append(
                {
                    "role": "user",
                    "content": "The response was truncated. Continue using shorter shell calls.",
                }
            )
            continue
        history.append(msg)
        if not calls:
            reason = "handoff"
            break
        for call in calls:
            fn = call["function"]
            try:
                args = json.loads(fn["arguments"])
                if not isinstance(args, dict) or not all(
                    isinstance(v, str) for v in args.values()
                ):
                    raise ValueError()
            except (ValueError, KeyError, TypeError):
                output = "Invalid tool call. Use a JSON object with string arguments."
            else:
                if fn["name"] == "shell" and set(args) == {"command"}:
                    output = box.command(args["command"])
                elif fn["name"] == "edit" and set(args) == {"path", "old", "new"}:
                    output = box.edit(**args)
                else:
                    output = "Invalid arguments. Check the tool schema."
            history.append(
                {"role": "tool", "tool_call_id": call["id"], "content": output}
            )
    return changes(original, box.files()), reason


def grade(image, script, key, patch):
    # Fresh container for every grade. The model never sees the private test runner or its output.
    with workspace(image) as box:
        protected = [
            name
            for name in box.files()
            if name.startswith(("test_", "tests/")) or name == "cdsapi.py"
        ]
        if set(protected).intersection(patch):
            return ["protected"]
        box.restore(patch)
        output = box.python(
            "import sys; exec(sys.stdin.read())", f"TICKET={key!r}\n" + script
        )
        errors = json.loads(output)
        if not isinstance(errors, list) or not all(isinstance(s, str) for s in errors):
            raise RuntimeError("Invalid grader output")
        return errors


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_pack(root):
    if root.is_relative_to(HERE.parents[1]):
        raise SystemExit("Keep the private pack outside the Git checkout.")
    if not (root / "tickets.json").is_file():
        raise SystemExit(f"Private tickets missing under {root}. See ASSISTED-EVAL.md.")
    tickets = json.loads((root / "tickets.json").read_text(encoding="utf-8"))
    for key, task in tickets.items():
        if (
            not re.fullmatch("[A-Z][0-9]+", key)
            or not task["prompt"]
            or not task["feedback"]
        ):
            raise ValueError("Invalid ticket")
        for notes in task["feedback"].values():
            if (
                not isinstance(notes, list)
                or len(notes) != 3
                or not all(isinstance(n, str) and n.strip() for n in notes)
            ):
                raise ValueError(f"Incomplete corrections for {key}")
    return tickets


def summary(results, models, keys):
    lines = [
        "# Assisted coding — local results",
        "",
        (
            "A: independent. B/C: one/two ordinary corrections. D: technical guidance. F: unresolved. "
            "Unscored includes missing runs or infrastructure failures. Only compare complete rows."
        ),
        "",
        "| Model | A | B | C | D | F | Unscored | A+B+C | Through D |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in models:
        counts = Counter(results.get((name, key)) for key in keys)
        success = sum(counts[c] for c in "ABC")
        n = len(keys) - counts[None]
        scores = [f"{v}/{n}" if n else "—" for v in (success, success + counts["D"])]
        lines.append(
            "| "
            + " | ".join(
                [name, *(str(counts[c]) for c in LEVELS), str(counts[None]), *scores]
            )
            + " |"
        )
    return "\n".join(lines) + "\n"


@contextmanager
def server(exe, model, cfg):
    unload_ollama(cfg)
    local = dict(cfg, server=dict(cfg["server"], ctx=32768))
    proc, url, identifier = start_llama(str(exe), model, local, reasoning_effort="low")
    try:
        yield url, identifier
    finally:
        stop_server(proc)


def execute(args):
    root = args.pack.resolve()
    tasks = load_pack(root)
    keys = list(dict.fromkeys(args.tickets or tasks))
    if set(keys) - tasks.keys():
        raise SystemExit("Unknown ticket ID")
    images = {}
    scripts = {}
    for group in sorted({k[0] for k in keys}):
        scripts[group] = "\n".join(
            (root / file).read_text(encoding="utf-8")
            for file in ("common.py", f"{group}.py")
        )
        tag = "assisted-v1-" + group.lower()
        probe = subprocess.run(
            ["docker", "image", "inspect", "--format", "{{.Id}}", tag],
            check=False,
            capture_output=True,
            text=True,
        )
        if args.rebuild or probe.returncode:
            subprocess.run(
                [sys.executable, str(root / "build.py"), str(HERE.parents[1]), group],
                check=True,
            )
        images[group] = docker("image", "inspect", "--format", "{{.Id}}", tag).strip()
    if args.action in ("prepare", "calibrate"):
        for key in keys:
            errors = grade(images[key[0]], scripts[key[0]], key, {})
            if (
                not errors
                or "regression" in errors
                or set(errors) - tasks[key]["feedback"].keys()
            ):
                raise RuntimeError(f"{key} baseline is not valid: {errors}")
            print(key, "baseline OK; missing:", *errors, flush=True)
            if args.action == "calibrate":
                for kind in ("good", "partial"):
                    patch = json.loads(
                        (root / kind / f"{key}.json").read_text(encoding="utf-8")
                    )
                    problems = grade(images[key[0]], scripts[key[0]], key, patch)
                    print(key, kind, problems, flush=True)
                    if (kind == "good") != (not problems) or "regression" in problems:
                        raise RuntimeError(f"{key}: {kind} control failed calibration")
        return
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    by_name = {m["name"]: m for m in cfg["models"]}
    names = list(dict.fromkeys(args.models or by_name))
    if set(names) - by_name.keys():
        raise SystemExit("Unknown model name")
    external_evals.LOGS = root / "logs"
    exe = args.llama.resolve()
    identity = [
        sha(exe),
        sha(Path(__file__)),
        sha(HERE / "assisted_sandbox.py"),
        sha(HERE / "external_evals.py"),
        platform.system(),
        cfg["server"],
    ]
    scores = {}

    def report():
        (root / "REPORT.md").write_text(summary(scores, names, keys), encoding="utf-8")

    failures = []
    for name in names:
        model = by_name[name]
        gguf = (HERE / model["gguf"]).resolve()
        st = gguf.stat()
        cache = (
            root
            / "hashes"
            / digest((str(gguf), st.st_size, st.st_mtime_ns, st.st_ctime_ns))
        )
        if cache.exists() and not args.force:
            weights = json.loads(cache.read_text())
        else:
            weights = sha(gguf)
            write_json(cache, weights)
        pending = []
        for key in keys:
            image, script = images[key[0]], scripts[key[0]]
            fingerprint = digest(
                [identity, model, weights, key, tasks[key], image, script]
            )
            path = root / "runs" / fingerprint / "state.json"
            state = {
                "model": name,
                "ticket": key,
                "identity": fingerprint,
                "image": image,
                "gguf_sha256": weights,
                "messages": [{"role": "system", "content": SYSTEM}],
                "rounds": [],
            }
            if path.exists() and not args.force:
                state = json.loads(path.read_text(encoding="utf-8"))
            if state.get("outcome"):
                scores[name, key] = state["outcome"]
                print(name, key, "cached", state["outcome"], flush=True)
            else:
                pending.append((key, path, state, image, script))
        if pending and args.action == "run":
            with server(exe, model, cfg) as (url, identifier):
                for key, path, state, image, script in pending:
                    print(name, key, "running", flush=True)
                    try:
                        if args.force and path.exists():
                            path.rename(path.with_name(f"old-{time.time_ns()}.json"))
                        with workspace(image) as box:
                            original = box.files()
                            setup = box.command(
                                'git init -q && echo -e "target/\\nbin/\\nobj/" >.git/info/exclude && git add . && git -c user.email=test@example.invalid -c user.name=Tester commit -qm base'
                            )
                            if not setup.startswith("exit: 0"):
                                raise RuntimeError(
                                    "Could not initialize private checkout: "
                                    + setup[:300]
                                )
                            if state["rounds"]:
                                box.restore(state["rounds"][-1]["patch"])
                            scores[name, key] = run_rounds(
                                state,
                                tasks[key],
                                partial(
                                    work,
                                    box=box,
                                    url=url,
                                    model=identifier,
                                    original=original,
                                ),
                                partial(grade, image, script, key),
                                partial(write_json, path),
                            )
                        print(name, key, scores[name, key], flush=True)
                    except (
                        RuntimeError,
                        subprocess.SubprocessError,
                        requests.RequestException,
                        ValueError,
                    ) as error:
                        failures.append((name, key))
                        print(name, key, "UNSCORED", error, file=sys.stderr, flush=True)
                    report()
    report()
    print(summary(scores, names, keys))
    if failures:
        raise SystemExit(
            f"{len(failures)} unscored sessions; correct the errors and rerun."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "calibrate", "run", "report"])
    parser.add_argument("--pack", type=Path, default=PACK)
    parser.add_argument("--config", type=Path, default=HERE / "config.yaml")
    parser.add_argument(
        "--llama", type=Path, default=HERE / ".bin/b13638/llama-server.exe"
    )
    parser.add_argument("--models", nargs="+")
    parser.add_argument("--tickets", nargs="+")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if args.action != "run" and args.force:
        parser.error("--force is only valid for run")
    execute(args)


if __name__ == "__main__":
    main()
