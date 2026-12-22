"""Offline check of publishing changed car models: which zips change, race with other pushes, what players then get."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_cars
from publish_cars import carsketch

LOG = "## Тековно ажурирање\nСтаро\n\n## Промени\n\n### 7.8\nА\n\n### 7.9\nБ\n\n## Архива на изданија\n\n### 6.9\nВ\n\n"


class GitHub:
    """The parts of the GitHub CLI the tool uses."""
    def __init__(self, catalog):
        self.head, self.n, self.releases, self.race = "c0", 0, {}, 0
        self.files = {publish_cars.CATALOG: json.dumps(catalog), publish_cars.CHANGELOG: LOG}

    def gh(self, *args, body=None):
        if args[0] == "release":
            what, tag = args[1:3]
            if what == "create":
                self.releases[tag] = {"draft": True, "assets": {}}
            elif what == "upload":
                self.releases[tag]["assets"][Path(args[3]).name] = Path(args[3]).read_bytes()
            elif what == "view":
                return json.dumps({"assets": [{"name": n, "size": len(d)} for n, d in self.releases[tag]["assets"].items()]})
            elif what == "edit":
                self.releases[tag]["draft"] = False
            elif what == "delete":
                del self.releases[tag]
            return ""
        path = args[1].split(publish_cars.REPO)[1].lstrip("/")
        if path == "":
            return json.dumps({"permissions": {"push": True}})
        if path == "git/ref/heads/main":
            return json.dumps({"object": {"sha": self.head}})
        if path.startswith("contents/"):
            return json.dumps({"sha": path[9:].split("?")[0]})
        if path.startswith("git/blobs/"):
            return json.dumps({"content": base64.b64encode(self.files[path[10:]].encode()).decode()})
        if path.startswith("releases"):
            return json.dumps([{"tag_name": t, "draft": r["draft"]} for t, r in self.releases.items()])
        if path.startswith("git/commits/"):
            return json.dumps({"tree": {"sha": "t"}})
        if path == "git/trees":
            self.tree = {f["path"]: f["content"] for f in body["tree"]}
            return json.dumps({"sha": "t"})
        if path == "git/commits":
            self.parent = body["parents"][0]
            return json.dumps({"sha": "new"})
        if path == "git/refs/heads/main":
            if self.race:
                self.race, self.head = self.race - 1, "other"
            if self.parent != self.head:
                raise RuntimeError("not a fast forward")
            self.head = body["sha"]
            self.files.update(self.tree)
            return json.dumps({"object": {"sha": self.head}})
        raise AssertionError(args)


class Publish(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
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
        self.github = GitHub({"release": "car-models-1", "zips": {"car-models-01.zip": entry}})
        self.github.releases["car-models-1"] = {"draft": False, "assets": {}}
        self.enterContext(patch.object(publish_cars, "gh", self.github.gh))
        self.addCleanup(carsketch._files.cache_clear)

    def model(self, stem, text, levels=publish_cars.car_update.LEVELS):
        for level in levels:
            (self.folder / f"{stem}{level}.glb").write_text(text + level)

    def sha(self):
        carsketch._files.cache_clear()
        return publish_cars.digests()

    def run_tool(self):
        (self.root / publish_cars.CATALOG).write_text(self.github.files[publish_cars.CATALOG])
        carsketch._files.cache_clear()
        with patch("time.sleep"):
            publish_cars.main()
        return json.loads(self.github.files[publish_cars.CATALOG])

    def test_nothing_changed(self):
        self.run_tool()
        self.assertEqual((self.github.head, list(self.github.releases)), ("c0", ["car-models-1"]))

    def test_changed_level_and_new_model(self):
        self.model("golf", "22", (".high",))
        self.model("lada", "1")
        self.github.race = 2                                  # two other pushes arrive first
        self.github.releases["car-models-2"] = {"draft": True, "assets": {"half": b""}}
        catalog = self.run_tool()
        release = self.github.releases["car-models-2"]
        self.assertFalse(release["draft"])
        self.assertEqual(sorted(release["assets"]), ["car-models-01.zip", "car-models-02.zip"])
        self.assertEqual(catalog["release"], "car-models-2")
        for name, entry in catalog["zips"].items():
            self.assertEqual(entry["release"], "car-models-2")
            self.assertEqual(entry["sha256"], hashlib.sha256(release["assets"][name]).hexdigest())
        text = self.github.files[publish_cars.CHANGELOG]
        line = "Обновени модели на возила: 2. Играта сама ги нуди за преземање при вклучување."
        self.assertIn(f"## Тековно ажурирање\n{line}\nСтаро\n", text)
        self.assertIn(f"### 7.9\nБ\n{line}\n\n## Архива", text)
        self.assertEqual(text.count(line), 2)
        self.run_tool()                                       # the same models again: nothing to do
        self.assertNotIn("car-models-3", self.github.releases)

    def test_broken_or_missing_model_waits(self):
        self.model("golf", "22")
        self.bad["golf"] = "half copied"
        self.run_tool()
        self.assertEqual(self.github.head, "c0")
        self.bad.clear()
        (self.folder / "yugo.glb").unlink()
        self.run_tool()
        self.assertEqual(self.github.head, "c0")


if __name__ == "__main__":
    unittest.main()
