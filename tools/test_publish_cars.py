"""Offline check of publishing changed car models: which zips change, race with other pushes, what players then get."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_cars
from publish_cars import carsketch

LOG = "## Тековно ажурирање\nСтаро\n\n## Промени\n\n### 7.8\nА\n\n### 7.9\nБ\n\n## Архива на изданија\n\n### 6.9\nВ\n\n"


def git(folder, *args):
    return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, encoding="utf-8").stdout.strip()


class Publish(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.github, root = root / "github.git", root / "game"
        self.folder = root / "assets/cars from sketches"
        self.folder.mkdir(parents=True)
        cache = root / "cache"
        for obj, name, value in ((carsketch, "DIR", str(self.folder)), (carsketch, "PACKS", str(self.folder / "packs")),
                                 (carsketch, "FILES", {"Golf": "golf", "Yugo": "yugo", "Lada": "lada"}),
                                 (publish_cars, "ROOT", str(root)), (publish_cars, "CACHE", str(cache)), (publish_cars, "PER_ZIP", 2),
                                 (publish_cars, "STAMPS", str(cache / "stamps")), (publish_cars, "OUT", str(root / "out")),
                                 (publish_cars, "broken", lambda stem: self.bad.get(stem)), (sys, "argv", ["publish_cars.py"])):
            self.enterContext(patch.object(obj, name, value))
        self.bad = {}
        self.root = root
        for stem in ("golf", "yugo"):
            self.model(stem, "1")
        entry = {"size": 1, "sha256": "x", "release": "car-models-1",
                 "models": {s: publish_cars.digest(s, self.sha()) for s in ("golf", "yugo")}}
        (root / "src").mkdir()
        (root / publish_cars.CATALOG).write_text(json.dumps({"release": "car-models-1", "zips": {"car-models-01.zip": entry}}))
        (root / publish_cars.CHANGELOG).write_text(LOG, encoding="utf-8")
        for who in ("AUTHOR", "COMMITTER"):
            self.enterContext(patch.dict(os.environ, {f"GIT_{who}_NAME": "t", f"GIT_{who}_EMAIL": "t@example.invalid"}))
        git(tmp.name, "init", "-q", "--bare", "-b", "main", "github.git")
        git(root, "init", "-q", "-b", "main")
        git(root, "remote", "add", "origin", str(self.github))
        git(root, "add", "src", publish_cars.CATALOG)
        git(root, "commit", "-qm", "start")
        git(root, "push", "-q", "origin", "main")
        self.start = git(root, "rev-parse", "HEAD")
        self.addCleanup(carsketch._files.cache_clear)

    def model(self, stem, text, levels=publish_cars.car_update.LEVELS):
        for level in levels:
            (self.folder / f"{stem}{level}.glb").write_text(text + level)

    def sha(self):
        carsketch._files.cache_clear()
        return publish_cars.digests()

    def run_tool(self):
        git(self.root, "pull", "-q", "origin", "main")
        carsketch._files.cache_clear()
        with patch("time.sleep"):
            publish_cars.main()
        return json.loads(git(self.github, "show", "main:" + publish_cars.CATALOG))

    def published(self):
        return git(self.github, "rev-parse", "main") != self.start or bool(git(self.github, "tag"))

    def test_nothing_changed(self):
        self.run_tool()
        self.assertFalse(self.published())

    def test_changed_level_and_new_model(self):
        self.model("golf", "22", (".high",))
        self.model("lada", "1")
        (self.root / "staged.txt").write_text("somebody is working here")
        git(self.root, "add", "staged.txt")
        before = git(self.root, "status", "--short"), git(self.root, "rev-parse", "HEAD")
        real, races = publish_cars.fetch_main, []

        def fetch():
            """Somebody else's push arrives right after the first two looks at main while publishing."""
            head = real()
            if git(self.github, "tag") and len(races) < 2:
                races.append(git(self.root, "commit-tree", head + "^{tree}", "-p", head, "-m", "other"))
                git(self.root, "push", "-q", "origin", races[-1] + ":refs/heads/main")
            return head
        with patch.object(publish_cars, "fetch_main", fetch):
            catalog = self.run_tool()
        self.assertEqual((git(self.root, "status", "--short"), git(self.root, "rev-parse", "HEAD")), before)
        self.assertIn(races[-1], git(self.github, "rev-list", "main"))
        commit = catalog["release"]
        self.assertEqual(git(self.github, "tag"), "cars-" + commit)
        self.assertEqual(git(self.github, "ls-tree", "--name-only", commit).split(), ["car-models-01.zip", "car-models-02.zip"])
        players = Path(self.root.parent, "player")
        for name, entry in catalog["zips"].items():
            data = subprocess.run(["git", "show", f"{commit}:{name}"], cwd=self.github, check=True, capture_output=True).stdout
            self.assertEqual((entry["commit"], entry["size"], entry["sha256"]), (commit, len(data), hashlib.sha256(data).hexdigest()))
            publish_cars.car_update._install(players, entry, data)
        got = {f.name: f.read_text() for f in (players / "assets/cars from sketches").iterdir()}
        self.assertEqual(got, {f.name: f.read_text() for f in self.folder.iterdir()})
        text = git(self.github, "show", "main:" + publish_cars.CHANGELOG) + "\n"
        line = "Обновени модели на возила: 2. Играта сама ги нуди за преземање при вклучување."
        self.assertIn(f"## Тековно ажурирање\n{line}\nСтаро\n", text)
        self.assertIn(f"### 7.9\nБ\n{line}\n\n## Архива", text)
        self.assertEqual(text.count(line), 2)
        self.run_tool()                                       # the same models again: nothing to do
        self.assertEqual(git(self.github, "tag"), "cars-" + commit)

    def test_broken_or_missing_model_waits(self):
        self.model("golf", "22")
        self.bad["golf"] = "half copied"
        self.run_tool()
        self.assertFalse(self.published())
        self.bad.clear()
        (self.folder / "yugo.glb").unlink()
        self.run_tool()
        self.assertFalse(self.published())


if __name__ == "__main__":
    unittest.main()
