"""Runner smoke tests. Run: uv run --with requests --with pyyaml -m unittest test_run_eval"""
import unittest
from contextlib import nullcontext
from unittest.mock import patch

import run_eval


class ReasoningEffortTest(unittest.TestCase):
    def test_effort_reaches_thinking_turn_and_quality_task(self):
        cfg = {
            "runs": 1, "max_tokens": 8, "speed_max_tokens": 8, "turn_max_tokens": 8,
            "server": {"ctx": 4096, "threads": 1, "port_base": 8090},
        }
        task = {"id": "quality", "prompt": "Quality prompt"}
        cases = (
            ({}, {}, None, "medium"),
            ({}, {"thinking_off": False}, "high", "high"),
            ({"reasoning_effort": "low"}, {}, None, "low"),
            ({"reasoning_effort": "low"}, {"reasoning_effort": "high"}, None, "high"),
            ({"reasoning_effort": "low"}, {"reasoning_effort": "medium",
                                          "reasoning_effort_map": {"high": "xhigh"}}, "high", "xhigh"),
        )
        for suite_config, model_config, profile, expected in cases:
            with (
                self.subTest(effort=expected),
                patch.object(run_eval, "TASKS", [task]),
                patch.object(run_eval, "unload_ollama"),
                patch.object(run_eval, "start_server", return_value=(object(), "http://test/v1")) as server,
                patch.object(run_eval, "model_name", return_value="model"),
                patch.object(run_eval, "stop_server"),
                patch.object(run_eval, "GpuWatch") as watch,
                patch.object(run_eval, "chat_stream", return_value=("OK", 0.1, 100, 1, False, 0.2)) as chat,
            ):
                gpu = watch.return_value.__enter__.return_value
                gpu.span.side_effect = lambda _: nullcontext()
                gpu.spilled.return_value = None
                model = {"name": "candidate", "gguf": "model.gguf", "_idx": 0, **model_config}
                result = run_eval.eval_model(model, {**cfg, **suite_config}, "llama-server",
                                             no_judge=True, effort_profile=profile)
                self.assertEqual(expected, server.call_args.kwargs["reasoning_effort"])
                fallback = not model.get('thinking_off', True)
                probes = [call for call in chat.call_args_list if call.args[2] == run_eval.SPEED_PROMPT]
                self.assertEqual(len(probes), 1)
                self.assertEqual(probes[0].kwargs['thinking'], fallback)
                self.assertEqual(probes[0].kwargs['reasoning_effort'], 'low' if fallback else 'none')
                self.assertEqual(result['speed']['decode_effort'], probes[0].kwargs['reasoning_effort'])
                self.assertEqual(result['speed']['ttft_ms_mean'], 100)
                self.assertEqual(result['speed']['turn_no_thinking_low'] is None, fallback)
                thinking_calls = [call for call in chat.call_args_list if call.kwargs.get('thinking', True)
                                  and call.args[2] in (run_eval.TURN_PROMPT, task['prompt'])]
                self.assertEqual([run_eval.TURN_PROMPT, task["prompt"]], [call.args[2] for call in thinking_calls])
                self.assertEqual([expected, expected], [call.kwargs["reasoning_effort"] for call in thinking_calls])
                self.assertEqual(expected, result["speed"]["reasoning_effort"])
