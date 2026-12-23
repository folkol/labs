"""Pipeline smoke tests. Run: uv run --with pyyaml -m unittest test_e2e"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import e2e
import external_evals


class E2ETest(unittest.TestCase):
    def test_setup_reuses_configured_gguf_with_ollama_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            cfg_path = here / "config.yaml"
            (here / "existing-weight").touch()
            cfg = {"models": [{"name": "qwen3.8-27b", "runner": "llama_server",
                               "ollama_name": "qwen3.8", "gguf": "existing-weight"}],
                   "judge": {"model": "qwen3.8:latest"}}
            with (
                patch.object(e2e, "HERE", here),
                patch.object(e2e, "CFG", cfg_path),
                patch.object(e2e, "MODELS", here / "models"),
                patch.object(e2e, "ollama_tags", return_value=[]),
                patch.object(e2e, "llama_cpp_cached", return_value=None),
            ):
                e2e.step_models(cfg)
            self.assertEqual(cfg["models"][0]["gguf"], "existing-weight")

    def test_runs_and_reports_both_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            cfg = here / "config.yaml"
            cfg.write_text("ollama: {base_url: http://localhost:11434/v1}\n", encoding="utf-8")
            with (
                patch.object(e2e, "HERE", here),
                patch.object(e2e, "CFG", cfg),
                patch.object(e2e, "step_deps"),
                patch.object(e2e, "step_models"),
                patch.object(e2e, "step_llama", return_value="llama-server"),
                patch.object(e2e, "step_ollama"),
                patch.object(e2e.subprocess, "run") as run,
                patch.object(external_evals, "run_external") as external,
            ):
                e2e.main()

            commands = [call.args[0][1:] for call in run.call_args_list]
            results = [str(here / f"results-{effort}.json") for effort in ("low", "high")]
            common = ["run_eval.py", "--config", str(cfg), "--llama", "llama-server"]
            self.assertEqual(commands[:2], [
                [*common, "--no-judge", "--effort-profile", effort, "--out", path]
                for effort, path in zip(("low", "high"), results)
            ])
            self.assertEqual(commands[2:4], [[*common, "--judge-only", "--out", path] for path in results])
            external.assert_called_once_with(["--config", str(cfg), "--llama", "llama-server",
                                              "--out", results[0], "--out", results[1]])
            self.assertEqual(commands[4:], [
                [str(here / "report.py"), "--results", path, "--out", str(here / f"REPORT-{effort}.md")]
                for effort, path in zip(("low", "high"), results)
            ])

    def test_tagged_pipeline_keeps_outputs_separate_and_manages_local_judge(self):
        here = Path("/test")
        cfg_path = here / "config-linux.yaml"
        cfg = {"judge": {"gguf": "judge.gguf"}}
        proc = Mock()
        with (
            patch.object(e2e, "HERE", here),
            patch.object(e2e, "step_judge", return_value=proc) as judge,
            patch.object(e2e.subprocess, "run") as run,
            patch.object(external_evals, "run_external") as external,
        ):
            e2e.run_pipeline(cfg, "llama-server", config_path=cfg_path,
                             judge_in_ollama=False, output_tag="linux",
                             report_note_template="Linux {effort}")

        judge.assert_called_once_with(cfg, "llama-server")
        proc.terminate.assert_called_once_with()
        proc.wait.assert_called_once_with(timeout=15)
        common = ["--config", str(cfg_path), "--llama", "llama-server"]
        results = [str(here / f"results-linux-{effort}.json") for effort in ("low", "high")]
        external.assert_called_once_with([*common, "--logs", str(here / "external_logs_linux"),
                                          "--out", results[0], "--out", results[1]])
        for call, effort, path in zip(run.call_args_list[-2:], ("low", "high"), results):
            self.assertEqual(call.args[0][1:], [str(here / "report.py"), "--results", path,
                             "--out", str(here / f"REPORT-linux-{effort}.md"), "--note", f"Linux {effort}"])

    def test_external_scores_are_shared_without_rerunning(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            cfg = here / "config.yaml"
            cfg.write_text("models: [{name: model}]\n", encoding="utf-8")
            results = [here / f"results-{effort}.json" for effort in ("low", "high")]
            for i, path in enumerate(results):
                path.write_text(json.dumps([{"name": "model", "tasks": {"local": {"score": i}}}]), encoding="utf-8")
            row = {"name": "model", "tasks": {"gsm8k": {"accuracy": 0.75}}}
            with (
                patch.object(external_evals, "CFG", cfg),
                patch.object(external_evals, "LOGS", here),
                patch.object(external_evals, "load_tasks"),
                patch.object(external_evals, "eval_model", return_value=row) as run,
                patch.dict(external_evals.os.environ),
            ):
                external_evals.main(["--out", str(results[0]), "--out", str(results[1])])
            run.assert_called_once()
            for i, path in enumerate(results):
                tasks = json.loads(path.read_text(encoding="utf-8"))[0]["tasks"]
                self.assertEqual(tasks["local"]["score"], i)
                self.assertEqual(tasks["gsm8k"]["score"], 75)
