import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class StartupConfigTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name in ("main.py", "config.schema.json", "config.json"):
            shutil.copy(root / name, self.folder)
        self.config = self.folder / "config.json"
        # No media dependencies or network access needed for a zero-video run.
        for module, symbol in (
            ("script_generator", "generate_script"),
            ("voice_engine", "process_scene_audio"),
            ("sound_fx", "ensure_sfx_library"),
            ("video_assembler", "build_video"),
        ):
            (self.folder / f"{module}.py").write_text(f"{symbol} = None\n", encoding="utf-8")

    def run_cli(self):
        return subprocess.run(
            [sys.executable, str(self.folder / "main.py"), "--batch", "0"],
            cwd=self.folder.parent, capture_output=True, text=True, timeout=15,
        )

    def test_valid_config_is_read_next_to_script(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_value_names_setting(self):
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config["mode"] = "unknown"
        self.config.write_text(json.dumps(config), encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("config.json", result.stderr)
        self.assertIn("mode", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_malformed_json_names_line(self):
        self.config.write_text("{", encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("config.json", result.stderr)
        self.assertIn("line 1", result.stderr)
