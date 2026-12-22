"""Offline check of the optional car model download: missing files, updates, and models put there by hand."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import car_update
import carsketch


class Cars(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "assets/cars from sketches"
        self.enterContext(patch.object(carsketch, "DIR", str(self.folder)))
        self.enterContext(patch.object(carsketch, "PACKS", str(self.folder / "packs")))
        self.addCleanup(carsketch._files.cache_clear)
        carsketch._files.cache_clear()
        (self.root / "assets").mkdir()

    def publish(self, **zips):
        self.server, catalog = {}, {}
        for name, models in zips.items():
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as z:
                for stem, text in models.items():
                    for level in car_update.LEVELS:
                        z.writestr(stem + level + ".glb", text + level)
            data = self.server[f"https://github.com/me/game/releases/download/r1/{name}"] = buffer.getvalue()
            catalog[name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "models": list(models), "release": "r1"}
        (self.root / "assets/cars_sketch.json").write_text(json.dumps({"release": "r1", "zips": catalog}))

    def update(self):
        release, todo = car_update.pending(self.root)
        progress = {"done": 0, "count": 0}
        with patch("urllib.request.urlopen", lambda url, timeout: io.BytesIO(self.server[url])), patch("time.sleep"):
            car_update.download(self.root, "me/game", release, todo, progress)
        self.assertEqual(progress["done"], sum(e["size"] for _n, e in todo))
        return [name for name, _e in todo]

    def read(self, name):
        return (self.folder / name).read_text()

    def test_download_and_update(self):
        self.assertEqual(car_update.pending(self.root), ("", []))                    # nothing published yet
        self.publish(a={"yugo 45": "1", "golf": "1"}, b={"lada": "1"})
        self.assertEqual(self.update(), ["a", "b"])
        self.assertEqual((self.read("yugo 45.glb"), self.read("golf.high.glb")), ("1", "1.high"))
        self.assertEqual(self.update(), [])
        self.publish(a={"yugo 45": "1", "golf": "2"}, b={"lada": "1"})
        self.assertEqual(self.update(), ["a"])
        self.assertEqual(self.read("golf.glb"), "2")
        (self.folder / "lada.ultra.glb").unlink()
        self.assertEqual(self.update(), ["b"])

    def test_own_models_stay(self):
        self.folder.mkdir()
        for level in car_update.LEVELS:
            (self.folder / f"golf{level}.glb").write_text("mine")
        self.publish(a={"golf": "1"})
        self.assertEqual(self.update(), [])
        self.publish(a={"golf": "1", "lada": "1"})
        self.assertEqual(self.update(), ["a"])
        self.assertEqual((self.read("golf.glb"), self.read("lada.glb")), ("mine", "1"))

    def test_damaged_download(self):
        self.publish(a={"golf": "1"})
        self.server = {url: data[:-1] + b"x" for url, data in self.server.items()}
        with self.assertRaises(ValueError):
            self.update()
        self.assertFalse(self.folder.exists())


if __name__ == "__main__":
    unittest.main()
