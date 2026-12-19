"""Offline distribution regression. Never uses the installed game data."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import fetch_world
import pack_world


class WorldPack(unittest.TestCase):
    def test_review(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            world, osm = folder / "world", folder / "osm"
            world.mkdir()
            osm.mkdir()
            for filename in pack_world.OSM_FILES:
                (osm / filename).write_text("[]")
            (world / "manifest.json").write_text(json.dumps({"version": 100, "sizes": {"meshes.bin": 3}}))
            (world / "meshes.bin").write_bytes(b"abc")
            (world / "compounds.json").write_text("{}")
            (world / "settings.json").write_text("private")
            archive = folder / "test.zip"
            dest = folder / "data"
            with patch("sys.argv", ["pack_world", "--world", str(world), "--osm", str(osm),
                                    "--out", str(archive), "--local"]):
                pack_world.main()
            with patch("urllib.request.urlopen", side_effect=AssertionError):
                fetch_world.review(str(archive), dest)
            actual = dest / "cache" / "world"
            self.assertEqual((actual / "meshes.bin").read_bytes(), b"abc")
            self.assertTrue((actual / "compounds.json").exists())
            self.assertFalse((actual / "settings.json").exists())
            self.assertEqual(set(p.name for p in (dest / "osm").iterdir()), set(pack_world.OSM_FILES))
            with self.assertRaises(FileExistsError):
                fetch_world.review(str(archive), dest)
            description = Path(str(archive) + ".json")
            meta = json.loads(description.read_text())
            self.assertNotIn("url", meta)
            meta["world_version"] -= 1
            description.write_text(json.dumps(meta))
            other = folder / "other"
            with self.assertRaisesRegex(ValueError, "version"):
                fetch_world.review(str(archive), other)
            self.assertFalse(other.exists())
            payload = archive.read_bytes()
            archive.write_bytes(b"!" + payload[1:])
            with self.assertRaisesRegex(ValueError, "checksum"):
                fetch_world.review(str(archive), other)
            self.assertFalse(other.exists())
            self.assertTrue(archive.exists())


if __name__ == "__main__":
    unittest.main()
