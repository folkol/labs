import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assisted_eval import compact, feedback, grade, load_pack, run_rounds, summary, work
from assisted_sandbox import changes, validate


class AssistedTests(unittest.TestCase):
    def setUp(self):
        self.task = {
            "prompt": "Build it",
            "feedback": {
                "alpha": ["symptom", "example", "strategy"],
                "beta": ["other", "details", "method"],
            },
        }
        self.state = {"rounds": [], "messages": []}

    def test_every_outcome_stops_at_first_success(self):
        for i, outcome in enumerate("ABCDF"):
            with self.subTest(outcome=outcome):
                state = {"rounds": [], "messages": []}
                verdicts = iter([["alpha"]] * i + [[]])
                saved = []
                self.assertEqual(
                    run_rounds(
                        state,
                        self.task,
                        lambda h: ({}, "done"),
                        lambda p, v=verdicts: next(v),
                        lambda s, dest=saved: dest.append(json.dumps(s)),
                    ),
                    outcome,
                )
                self.assertEqual(len(saved), min(i + 1, 4))
                self.assertEqual(json.loads(saved[-1])["outcome"], outcome)
                self.assertEqual(
                    [m["content"] for m in state["messages"]],
                    [
                        "Build it",
                        *[
                            "Please revise the current change. " + v
                            for v in ["symptom", "example", "strategy"][:i]
                        ],
                    ],
                )

    def test_only_active_problems_get_feedback(self):
        self.assertEqual(
            feedback(["beta", "alpha", "alpha"], self.task["feedback"], 0),
            "Please revise the current change. symptom other",
        )
        verdicts = iter([["beta"], ["alpha"], ["beta"], []])
        run_rounds(
            self.state,
            self.task,
            lambda h: ({}, "done"),
            lambda p: next(verdicts),
            lambda s: None,
        )
        self.assertEqual(
            [m["content"].split()[-1] for m in self.state["messages"]],
            ["it", "other", "example", "method"],
        )

    def test_transient_grader_failure_not_scored_resume_last_checkpoint(self):
        verdicts = iter([["alpha"]])
        saved = []
        with self.assertRaises(StopIteration):
            run_rounds(
                self.state,
                self.task,
                lambda h: ({"x.py": "print(2)"}, "done"),
                lambda p: next(verdicts),
                lambda s: saved.append(json.dumps(s)),
            )
        checkpoint = json.loads(saved[-1])
        self.assertNotIn("outcome", checkpoint)
        self.assertEqual(
            run_rounds(
                checkpoint,
                self.task,
                lambda h: ({}, "done"),
                lambda p: [],
                lambda s: None,
            ),
            "B",
        )
        self.assertEqual(len(checkpoint["messages"]), 2)

    def test_guardrails(self):
        for path in ("../start", "/home/x", "abc/../a", "a\\x", "./x"):
            with self.assertRaises(ValueError):
                validate({path: "test"})
        self.assertEqual(
            changes({"a": "old", "d": "to delete"}, {"a": "new", "b": "add"}),
            {"a": "new", "d": None, "b": "add"},
        )
        with patch("assisted_eval.workspace") as workspace:
            box = workspace.return_value.__enter__.return_value
            box.files.return_value = {"tests/a.rs": "test"}
            self.assertEqual(
                grade("test", "", "R1", {"tests/a.rs": None}), ["protected"]
            )
            box.python.assert_not_called()

    def test_compaction_never_leaves_an_orphan_tool_response(self):
        history = [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "ticket"},
            {"role": "assistant", "tool_calls": ["x" * 2000]},
            {"role": "tool", "content": "ok"},
            {"role": "user", "content": "review"},
        ]
        self.assertEqual(compact(history, 100), [history[0], history[1], history[4]])

    def test_public_summary_omits_ticket_details_and_missing_results(self):
        scores = {("m", "secretA"): "C", ("m", "secretB"): "D", ("m", "secretC"): "F"}
        result = summary(scores, ["m"], ["secretA", "secretB", "secretC", "secretD"])
        self.assertIn("0 | 0 | 1 | 1 | 1 | 1 | 1/3 | 2/3", result)
        self.assertNotIn("secret", result)

    def test_pack_requires_all_three_corrections(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            self.task["feedback"]["alpha"].pop()
            (path / "tickets.json").write_text(json.dumps({"E1": self.task}))
            with self.assertRaises(ValueError):
                load_pack(path)

    def test_native_tool_loop_preserves_workspace(self):
        tool = {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "one",
                    "function": {"name": "shell", "arguments": '{"command":"pwd"}'},
                }
            ],
        }
        with (
            patch(
                "assisted_eval.completion",
                side_effect=[
                    {"message": tool, "finish_reason": "tool_calls"},
                    {
                        "message": {"role": "assistant", "content": "done"},
                        "finish_reason": "stop",
                    },
                ],
            ),
            patch("assisted_eval.workspace") as box,
        ):
            box.files.return_value = {"file.py": "x=1"}
            box.command.return_value = "/work"
            history = []
            self.assertEqual(
                work(history, box, "", "", {}), ({"file.py": "x=1"}, "handoff")
            )
            box.command.assert_called_once_with("pwd")
            self.assertEqual(history[1]["tool_call_id"], "one")
