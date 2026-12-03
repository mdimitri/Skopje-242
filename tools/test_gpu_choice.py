"""Windows GPU selection and fail-closed diagnostics, without changing graphics settings."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import gpu_choice as gpu


@unittest.skipUnless(sys.platform == "win32", "Windows graphics preferences")
class GraphicsTest(unittest.TestCase):
    def test_renderer_names_keep_model_numbers(self):
        self.assertTrue(gpu.matches("Intel(R) Iris(R) Xe Graphics", "Intel Iris Xe Graphics"))
        self.assertTrue(gpu.matches("NVIDIA GeForce RTX 4070 Laptop GPU",
                                    "NVIDIA GeForce RTX 4070 Laptop GPU/PCIe/SSE2"))
        self.assertFalse(gpu.matches("NVIDIA GeForce RTX 4070", "NVIDIA GeForce RTX 4070 Ti"))
        self.assertFalse(gpu.matches("NVIDIA GeForce RTX 4070", "Intel Iris Xe Graphics"))

    def test_wrong_adapter_stops_with_windows_instructions(self):
        import pyray as rl
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
        rl.init_window(32, 32, "GPU verification")
        self.addCleanup(rl.close_window)
        with tempfile.TemporaryDirectory() as root, patch.object(sys, "argv", ["main.py", "--test", "1"]), \
                patch.multiple(gpu, ROOT=Path(root), targets=("Expected GPU", "Other GPU"),
                               device_ids=(b"expected", b"other"), preference=0), \
                patch.object(gpu, "renderer_id", return_value=b"other"), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                gpu.verify()
            self.assertEqual(error.exception.code, 1)
            message = (Path(root) / "logs/gpu-error.log").read_text(encoding="utf-8")
            for text in (sys.executable, "Expected GPU", gpu.active, "Display", "Graphics", "High performance"):
                self.assertIn(text, message)


if __name__ == "__main__":
    unittest.main()
