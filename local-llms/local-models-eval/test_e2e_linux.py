"""Linux setup tests: uv run --with pyyaml -m unittest test_e2e_linux."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

spec = importlib.util.spec_from_file_location("e2e_linux", Path(__file__).with_name("e2e-linux.py"))
linux = importlib.util.module_from_spec(spec)
spec.loader.exec_module(linux)


class LinuxWeightsTest(unittest.TestCase):
    def test_exact_windows_weights_are_preferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            windows = here / "windows"
            storage = here / "storage"
            checkout = windows / "Users/test/code/labs/local-llms/local-models-eval"
            cfg = yaml.safe_load(linux.SRC_CFG.read_text(encoding="utf-8"))
            expected = []
            for model in cfg["models"]:
                gguf = model["gguf"]
                if gguf.startswith("C:/"):
                    weight = windows / gguf[3:]
                elif gguf.startswith("E:/"):
                    weight = storage / gguf[3:]
                else:
                    weight = checkout / gguf
                    local = here / gguf
                    local.parent.mkdir(parents=True, exist_ok=True)
                    local.touch()
                weight.parent.mkdir(parents=True, exist_ok=True)
                weight.touch()
                expected.append(str(weight.resolve()))
            with patch.object(linux, "HERE", here):
                linux.resolve_models(cfg, [windows, storage])
            self.assertEqual([m["gguf"] for m in cfg["models"]], expected)

    def test_missing_weight_stops_before_downloading(self):
        cfg = {"models": [{"name": "missing", "gguf": "C:/missing.gguf"}]}
        with self.assertRaisesRegex(SystemExit, "no weights were downloaded"):
            linux.resolve_models(cfg, [])
