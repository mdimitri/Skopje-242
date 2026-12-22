"""Offline Ultra publisher, incremental install and skip checks."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pack_ultra
import ultra_update
import updater


class Ultra(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        (root / "assets").mkdir()
        self.catalog = root / "assets/ultra.json"
        self.enterContext(patch.object(pack_ultra, "ROOT", root))
        self.enterContext(patch.object(pack_ultra, "CATALOG", self.catalog))
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "user.name", "Test")
        self.git("remote", "add", "origin", str(root))

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root)

    def model(self, batch, name, revision=1):
        folder = self.root / batch / name
        folder.mkdir(parents=True)
        raw = name.encode()
        model = name + ".glb"
        (folder / model).write_bytes(raw)
        (folder / "extra.dxf").write_bytes(b"unused")
        (folder / "manifest.json").write_text(json.dumps([dict(
            name=model, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), revision=revision)]))

    def test_partial_batch_and_recovery(self):
        self.model("first", "osm_a")
        self.model("first", "osm_b")
        pack_ultra.publish(self.root / "first")
        counts = []
        first, todo = ultra_update.pending(self.root, lambda i, n: counts.append((i, n)))
        self.assertEqual(counts, [(1, 2), (2, 2)])
        self.assertEqual(len(todo), 2)
        for name, entry in todo:
            data = self.git("show", first + ":" + name + ".zip")
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                self.assertEqual(archive.namelist(), [name + ".glb", "manifest.json"])
            ultra_update._install(self.root, name, entry, data)
        self.assertFalse(ultra_update.pending(self.root)[1])
        self.assertFalse(list(self.root.rglob("*.zip")))
        self.model("partial", "osm_b", 2)
        pack_ultra.publish(self.root / "partial")
        second, todo = ultra_update.pending(self.root)
        self.assertEqual([n for n, _ in todo], ["osm_b"])
        self.assertEqual(self.git("diff", "--name-only", first, second).splitlines(), [b"osm_b.zip"])
        self.assertEqual(len(json.loads(self.catalog.read_bytes())["buildings"]), 2)
        name, entry = todo[0]
        bad = self.git("show", first + ":osm_b.zip")
        with self.assertRaises(ValueError):
            ultra_update._install(self.root, name, entry, bad)
        self.assertEqual(json.loads((self.root / "assets/buildings/osm_b/manifest.json").read_bytes())[0]["revision"], 1)
        pack_ultra.publish(self.root / "partial")
        self.assertEqual(ultra_update.pending(self.root)[0], second)

    def test_skip(self):
        self.model("batch", "osm_a")
        pack_ultra.publish(self.root / "batch")
        size = ultra_update.pending(self.root)[1][0][1]["size"]
        with patch.object(updater, "ROOT", str(self.root)), patch.object(updater, "rl") as rl, \
                patch.object(updater, "_prompt", return_value=False) as prompt, patch.object(ultra_update, "_fetch") as fetch:
            rl.window_should_close.return_value = False
            def wait(job, draw):
                result = job()
                draw()
                return result
            screen = []
            for _ in range(2):
                updater.check_ultra(wait, None, screen.append)
            self.assertEqual(screen, ["Проверка на моделите „Ултра“ 1/1"] * 2)
            prompt.assert_called_once()
            self.assertEqual(prompt.call_args.kwargs["ultra"][:2], (1, size))
            with patch.object(updater, "GAME_VERSION", "next"):
                updater.check_ultra(wait, None, screen.append)
            self.assertEqual(prompt.call_count, 2)
            fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
