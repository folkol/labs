import unittest
from unittest.mock import Mock, patch

import context_grid


class ContextGridTests(unittest.TestCase):
    def test_parse_sizes_accepts_k_and_deduplicates(self):
        self.assertEqual(context_grid.parse_sizes("32k,16384,16k"), [16384, 32768])

    def test_extract_timings_supports_llama_cpp_fields(self):
        payload = {"timings": {"prompt_n": 100, "prompt_ms": 200,
                               "predicted_n": 20, "predicted_ms": 100}}
        values = context_grid.extract_timings(payload)
        self.assertEqual(values[:4], (100, 20, 200, 100))

    @patch("context_grid.requests.post")
    def test_run_ollama_uses_independent_num_ctx(self, post):
        response = Mock()
        response.json.return_value = {"prompt_eval_count": 1000, "prompt_eval_duration": 2_000_000_000,
                                      "eval_count": 100, "eval_duration": 1_000_000_000}
        response.raise_for_status.return_value = None
        post.return_value = response
        messages = [{"role": "user", "content": "hello"}]
        result = context_grid.run_ollama("http://localhost:11434", "qwen3.8", messages, 100, 65536, 10)
        self.assertEqual(post.call_args.args[0], "http://localhost:11434/api/chat")
        self.assertEqual(post.call_args.kwargs["json"]["options"]["num_ctx"], 65536)
        self.assertEqual(result["prompt_tps"], 500)
        self.assertEqual(result["decode_tps"], 100)

    @patch("context_grid.requests.post")
    def test_make_prompt_can_expand(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.side_effect = [{"tokens": list(range(100))},
                                     {"tokens": list(range(1000))}]
        post.return_value = response
        text, count = context_grid.make_prompt("http://localhost:8090", "m", 1000, "x", {})
        self.assertEqual(count, 1000)
        self.assertGreater(len(text), 1000)


if __name__ == "__main__":
    unittest.main()
