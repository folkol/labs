"""Pipeline smoke tests. Run: uv run --with pyyaml -m unittest test_e2e"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from e2e_workflow import Workflow, write_json

import e2e
import external_evals


class E2ETest(unittest.TestCase):
    def test_benchmark_preflight_fails_before_preparing_weights(self):
        with patch.object(e2e.shutil, "which", return_value=None), patch.object(e2e, "step_models") as prepare:
            with self.assertRaisesRegex(SystemExit, "HumanEval and MBPP.*not found on PATH"):
                e2e.main()
        prepare.assert_not_called()

    def test_docker_preflight_checks_engine_and_compose(self):
        cases = [([None], "daemon is not reachable"), (["windows/29.0"], "Linux containers"),
                 (["linux/29.0", None], "docker compose version")]
        for responses, message in cases:
            with (self.subTest(responses=responses), patch.object(e2e.shutil, "which", return_value="docker"),
                  patch("e2e_workflow.probe", side_effect=responses)):
                with self.assertRaisesRegex(SystemExit, message):
                    e2e.require_coding_sandbox()
        with (patch.object(e2e.shutil, "which", return_value="docker"),
              patch("e2e_workflow.probe", side_effect=["linux/29.0", "Docker Compose version v2"])):
            self.assertEqual(e2e.require_coding_sandbox(), ("linux/29.0", "Docker Compose version v2"))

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

    def test_full_workflow_reuses_unchanged_models_and_redraws(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            cfg_path = here / "config-linux.yaml"
            cfg = {"judge": {"gguf": "judge.gguf"}, "models": [{"name": "first", "gguf": "first.gguf"}]}
            for name in ("run_eval.py", "tasks.py", "gpu_watch.py", "official_server.py",
                         "external_evals.py", "agent_eval.py", "context_grid.py", "first.gguf", "second.gguf"):
                (here / name).touch()
            calls = []
            proc = Mock()

            def arg(args, flag):
                return args[args.index(flag) + 1]

            def run(*args):
                script = Path(args[1]).name
                if "--no-judge" in args:
                    name = arg(args, "--models")
                    calls.append(("local", arg(args, "--effort-profile"), name))
                    write_json(Path(arg(args, "--out")), [{"name": name, "tasks": {"local": {"score": 100}}}])
                elif "--judge-only" in args:
                    rows = json.loads(Path(arg(args, "--out")).read_text(encoding="utf-8"))
                    calls.append(("judge", tuple(r["name"] for r in rows)))
                elif script == "context_grid.py":
                    name = arg(args, "--model")
                    calls.append(("grid", name))
                    (Path(arg(args, "--output-dir")) / "grid.csv").write_text("status,error\nok,\n", encoding="utf-8")
                else:
                    calls.append(("render", args[2] if args[0] == "uv" else script))

            def external(args):
                path = Path(arg(args, "--out"))
                effort = arg(args, "--reasoning-effort") if "--reasoning-effort" in args else "none"
                names = args[args.index("--models") + 1:]
                calls.append(("external", effort, tuple(names)))
                self.assertEqual(arg(args, "--sandbox"), "docker")
                self.assertIn("--mbpp", args)
                write_json(path, [{"name": name, "tasks": {t: {"score": 80 if effort == "none" else 90}
                           for t in ("ifeval", "gsm8k", "humaneval", "mbpp")}} for name in names])

            with (
                patch.object(e2e, "HERE", here),
                patch.object(e2e, "step_judge", return_value=proc) as judge,
                patch.object(e2e.shutil, "which", return_value=None),
                patch("e2e_workflow.probe", return_value=None),
                patch.object(Workflow, "run", side_effect=run),
                patch.object(external_evals, "run_external", side_effect=external),
                patch('agent_eval.sandbox_image', return_value='image-id'),
                patch('agent_eval.evaluate', return_value={'tools': {'passed': True}}) as agents,
            ):
                def pipeline(**kwargs):
                    e2e.run_pipeline(cfg, "llama-server", config_path=cfg_path, judge_in_ollama=False,
                                     docker=("linux/29.0", "compose v2"), output_tag="linux", **kwargs)

                pipeline()
                self.assertEqual([x for x in calls if x[0] != "render"], [
                    ("local", "low", "first"), ("local", "high", "first"), ("judge", ("first", "first")),
                    ("external", "none", ("first",)), ("external", "low", ("first",)),
                    ("external", "high", ("first",)), ("grid", "first"),
                ])
                agents.assert_called_once()
                judge.assert_called_once()
                proc.terminate.assert_called_once()
                calls.clear()
                pipeline()
                agents.assert_called_once()
                self.assertEqual(calls, [("render", "report.py"), ("render", "report.py"),
                                         ("render", "plot-context-grid.py"), ("render", "plot-context-summary.py")])
                calls.clear()
                cfg["models"].append({"name": "second", "gguf": "second.gguf"})
                pipeline()
                self.assertEqual([x for x in calls if x[0] != "render"], [
                    ("local", "low", "second"), ("local", "high", "second"), ("judge", ("second", "second")),
                    ("external", "none", ("second",)), ("external", "low", ("second",)),
                    ("external", "high", ("second",)), ("grid", "second"),
                ])
                for effort in ("low", "high"):
                    rows = json.loads((here / f"results-linux-{effort}.json").read_text(encoding="utf-8"))
                    self.assertEqual([r["name"] for r in rows], ["first", "second"])
                    self.assertTrue(rows[1]['agents_low']['tools']['passed'])
                    self.assertEqual(agents.call_count, 2)
                    self.assertEqual(rows[1]["tasks"]["ifeval"]["score"], 80)
                    self.assertEqual(rows[1]["external_thinking"]["ifeval"]["score"], 90)
                calls.clear()
                (here / "second.gguf").write_bytes(b"new weights")
                pipeline()
                self.assertNotIn(("grid", "first"), calls)
                self.assertIn(("grid", "second"), calls)
                self.assertIn(("external", "high", ("second",)), calls)
                self.assertNotIn(("local", "low", "first"), calls)
                calls.clear()
                pipeline(force=True)
                self.assertIn(("grid", "first"), calls)
                self.assertIn(("grid", "second"), calls)

    def test_workflow_fails_if_a_required_coding_eval_cannot_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            for name in ("external_evals.py", "gpu_watch.py", "official_server.py"):
                (here / name).touch()
            with patch("e2e_workflow.probe", return_value=None):
                workflow = Workflow(here, {"models": [{"name": "candidate"}]}, here / "config.yaml",
                                    "llama-server", "windows", force=False, log=Mock(),
                                    ollama_tags={}, ollama_url="")

            def external(args):
                output = Path(args[args.index("--out") + 1])
                write_json(output, [{"name": "candidate", "tasks": {
                    "humaneval": {"score": 0}, "mbpp": {"score": None, "details": {"error": "image pull failed"}},
                }}])

            with self.assertRaisesRegex(SystemExit, r"mbpp could not complete for candidate .*image pull failed"):
                workflow.external("low", external, docker=("linux/29.0", "compose v2"))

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
