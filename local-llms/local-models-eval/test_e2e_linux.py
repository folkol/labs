"""Linux setup tests: uv run --with pyyaml -m unittest test_e2e_linux."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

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

    def test_mount_is_only_requested_for_unresolved_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            disk = Path(tmp)
            (disk / "cached.gguf").touch()
            for initial, calls in (([disk], 0), ([], 1)):
                cfg = {"models": [{"name": "cached", "gguf": "C:/cached.gguf"}]}
                mount = Mock(return_value=[disk])
                linux.resolve_models(cfg, initial, mount_missing=mount)
                self.assertEqual(mount.call_count, calls)
                self.assertEqual(cfg["models"][0]["gguf"], str(disk / "cached.gguf"))

    def test_missing_weight_stops_before_downloading(self):
        cfg = {"models": [{"name": "missing", "gguf": "C:/missing.gguf"}]}
        with self.assertRaisesRegex(SystemExit, "no weights were downloaded"):
            linux.resolve_models(cfg, [])


class LinuxAdapterTest(unittest.TestCase):
    def test_serve_resolves_only_the_selected_model_and_skips_benchmarks(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            src = here / "config.yaml"
            dest = here / "config-linux.yaml"
            weight = here / "selected model.gguf"
            weight.touch()
            original = ("models:\n"
                        "- {name: missing, gguf: 'E:/missing.gguf'}\n"
                        "- {name: selected, gguf: 'E:/selected model.gguf'}\n"
                        "server: {min_llama_build: 13604, ctx: 8192}\n")
            src.write_text(original, encoding="utf-8")
            exe = here / "llama-server"
            with (
                patch.object(linux.sys, "platform", "linux"),
                patch.object(linux, "SRC_CFG", src),
                patch.object(linux, "CFG", dest),
                patch.object(linux.shutil, "which", return_value="nvidia-smi"),
                patch.object(linux, "windows_disks", return_value=[here]),
                patch.object(linux, "cuda_version", return_value=(13, 2)),
                patch.object(linux, "step_llama", return_value=exe) as setup,
                patch.object(linux.os, "execv") as launch,
                patch.object(linux.e2e, "run_pipeline") as run,
            ):
                linux.main(serve="selected", port=8091, alias="local")
                setup.assert_called_once_with(13604, (13, 2))
                launch.assert_called_once_with(exe, [
                    str(exe), "-m", str(weight), "--alias", "local", "--jinja",
                    "-ngl", "99", "-c", "8192", "--host", "127.0.0.1", "--port", "8091",
                ])
                run.assert_not_called()
            self.assertFalse(dest.exists())
            self.assertEqual(src.read_text(encoding="utf-8"), original)

    def test_prepared_config_is_passed_to_shared_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            here = Path(tmp)
            src = here / "config.yaml"
            dest = here / "config-linux.yaml"
            (here / "cached.gguf").touch()
            src.write_text("models: [{name: qwen3.8-27b, gguf: 'E:/cached.gguf'}]\n"
                           "judge: {model: 'qwen3.8:latest'}\n", encoding="utf-8")
            with (
                patch.object(linux.sys, "platform", "linux"),
                patch.object(linux, "SRC_CFG", src),
                patch.object(linux, "CFG", dest),
                patch.object(linux.shutil, "which", return_value="nvidia-smi"),
                patch.object(linux, "windows_disks", return_value=[here]),
                patch.object(linux, "cuda_version", return_value=(13, 2)),
                patch.object(linux, "step_llama", return_value="llama-server"),
                patch.object(linux.e2e, "ollama_tags", return_value=[]),
                patch.object(linux.e2e, "require_coding_sandbox", return_value=("linux/29.0", "compose v2")) as docker,
                patch.object(linux.e2e, "run_pipeline") as run,
            ):
                linux.main(prepare_only=True)
                self.assertTrue(dest.is_file())
                run.assert_not_called()
                docker.assert_not_called()
                linux.main()
                docker.assert_called_once()

            cfg = yaml.safe_load(dest.read_text(encoding="utf-8"))
            self.assertEqual(cfg["judge"]["gguf"], str(here / "cached.gguf"))
            run.assert_called_once_with(cfg, "llama-server", config_path=dest, judge_in_ollama=False,
                                        docker=("linux/29.0", "compose v2"), output_tag="linux", force=False,
                                        report_note_template=(
                                            "Linux run, {effort} profile; judge: qwen3.8 via llama-server"))


class LinuxCudaTest(unittest.TestCase):
    def test_selects_driver_compatible_server_and_not_runtime(self):
        names = ["llama-b13649-bin-ubuntu-cuda-13.5-x64.tar.gz",
                 "llama-b13649-bin-ubuntu-cuda-12.8-arm64.tar.gz",
                 "cudart-llama-b13649-bin-ubuntu-cuda-12.8-x64.tar.gz",
                 "llama-b13649-bin-ubuntu-cuda-12.8-x64.tar.gz"]
        release = {"assets": [{"name": name} for name in names]}
        self.assertEqual(linux.cuda_asset(release, (13, 2))["name"], names[3])
        self.assertEqual(linux.cuda_asset(release, (13, 5))["name"], names[0])
        self.assertIsNone(linux.cuda_asset(release, (12, 7)))
