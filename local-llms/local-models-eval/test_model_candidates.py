import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

import e2e
import external_evals
import run_eval


class ModelCandidateTest(unittest.TestCase):
    def test_download_only_stops_after_model_setup(self):
        with (
            patch.object(e2e, "CFG") as cfg,
            patch.object(e2e, "step_deps"),
            patch.object(e2e, "step_models") as models,
            patch.object(e2e, "step_llama") as llama,
            patch.object(e2e, "step_ollama") as ollama,
            patch.object(e2e.subprocess, "run") as run,
        ):
            cfg.read_text.return_value = "models: []"
            e2e.main(download_only=True)
        models.assert_called_once_with({"models": []})
        llama.assert_not_called()
        ollama.assert_not_called()
        run.assert_not_called()

    def test_build_floor_accepts_new_binary_and_rejects_old_one(self):
        for build in (13056, 13604, 13605):
            with self.subTest(build=build), patch.object(
                e2e.subprocess, "run", return_value=SimpleNamespace(
                    returncode=0, stdout="", stderr=f"version: 1.2.0 (build {build}, commit abc)"
                )
            ):
                self.assertEqual(e2e.llama_meets_build("llama-server", 13604), build >= 13604)
                self.assertEqual(e2e.release_meets_build(f"b{build}", 13604), build >= 13604)

    def test_cuda_runtime_matches_the_selected_binary(self):
        binary = {"name": "llama-b13604-bin-win-cuda-13.5-x64.zip"}
        wrong = {"name": "cudart-llama-bin-win-cuda-12.4-x64.zip"}
        matching = {"name": "cudart-llama-bin-win-cuda-13.5-x64.zip"}
        self.assertEqual(e2e.cuda_runtime_asset({"assets": [binary, wrong, matching]}, binary), matching)

    def test_thinking_only_model_skips_off_probes_but_runs_on_turn(self):
        cfg = {"runs": 1, "max_tokens": 8, "speed_max_tokens": 8, "turn_max_tokens": 8,
               "server": {"ctx": 4096, "threads": 1, "port_base": 8090}}
        model = {"name": "candidate", "gguf": "model.gguf", "_idx": 0, "thinking_off": False}
        with (
            patch.object(run_eval, "TASKS", []),
            patch.object(run_eval, "unload_ollama"),
            patch.object(run_eval, "start_server", return_value=(object(), "http://test/v1")),
            patch.object(run_eval, "model_name", return_value="model"),
            patch.object(run_eval, "stop_server"),
            patch.object(run_eval, "GpuWatch") as watch,
            patch.object(run_eval, "chat_stream", return_value=("OK", 0.1, 100, 1, False, 0.2)) as chat,
        ):
            gpu = watch.return_value.__enter__.return_value
            gpu.span.side_effect = lambda _: nullcontext()
            gpu.spilled.return_value = None
            result = run_eval.eval_model(model, cfg, "llama-server", no_judge=True, effort_profile="high")
        self.assertEqual(["Say OK.", run_eval.SPEED_PROMPT, run_eval.TURN_PROMPT],
                         [call.args[2] for call in chat.call_args_list])
        self.assertEqual(['high', 'low', 'high'], [c.kwargs['reasoning_effort'] for c in chat.call_args_list])
        self.assertTrue(all(call.kwargs["thinking"] for call in chat.call_args_list))
        self.assertEqual(100, result["speed"]["tok_per_s_mean"])
        self.assertIsNone(result["speed"]["turn_no_thinking_low"])
        self.assertEqual(0.2, result["speed"]["turn_medium"]["seconds_mean"])

    def test_thinking_only_model_has_no_external_scores(self):
        model = {"name": "candidate", "thinking_off": False}
        result = external_evals.eval_model(model, {}, [("mbpp", object())], None)
        self.assertIsNone(result["tasks"]["mbpp"]["accuracy"])
        self.assertIn("thinking-off", result["tasks"]["mbpp"]["error"])

    def test_incomplete_coding_eval_cannot_report_a_partial_accuracy(self):
        log = SimpleNamespace(status="success", results=SimpleNamespace(total_samples=20, completed_samples=19))
        for task in ("humaneval", "mbpp"):
            with self.subTest(task=task):
                result = external_evals.score_of(log, task)
                self.assertIsNone(result["accuracy"])
                self.assertIn("19/20 samples completed", result["error"])

    def test_external_thinking_on_runs_thinking_only_model(self):
        model = {"name": "muse-glimmer-1.5-30b", "runner": "llama_server", "thinking_off": False}
        args = SimpleNamespace(llama="llama-server", limit=20)
        proc, base_url, model_id = object(), "http://test/v1", "glimmer"
        inspect_eval = Mock()
        with (
            patch.dict("sys.modules", {"inspect_ai": SimpleNamespace(eval=inspect_eval)}),
            patch.object(external_evals, "unload_ollama"),
            patch.object(external_evals, "start_llama", return_value=(proc, base_url, model_id)) as start,
            patch.object(external_evals, "stop_server"),
            patch.object(external_evals, "LOGS"),
            patch.object(external_evals, "GpuWatch") as watch,
            patch.object(external_evals, "score_of", return_value={"accuracy": 0.8, "error": None}),
        ):
            watch.return_value.__enter__.return_value.spilled.return_value = None
            result = external_evals.eval_model(model, {}, [("gsm8k", object())], args, reasoning_effort="low")
        start.assert_called_once_with("llama-server", model, {}, reasoning_effort="low")
        self.assertEqual("low", inspect_eval.call_args.kwargs["reasoning_effort"])
        self.assertEqual("low", result["reasoning_effort"])
        self.assertEqual(0.8, result["tasks"]["gsm8k"]["accuracy"])
