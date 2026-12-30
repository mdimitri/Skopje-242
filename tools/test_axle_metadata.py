"""Compare traffic's hub measurements to every rendered wheel at all vehicle detail levels."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import carmesh
import carsketch


class TestAxleMetadata(unittest.TestCase):
    def test_installed_models(self):
        seen = set()
        with patch.dict(os.environ, SK242_CAR_ULTRA="1"), patch.object(carsketch, "FACTS", {}):
            for level in carsketch.LEVELS:
                with carmesh.detail(level):
                    for name, info in carmesh.index().items():
                        if info.get("built"):
                            continue
                        file = carmesh.mesh_file(name)
                        if (name, file) in seen:
                            continue
                        seen.add((name, file))
                        carsketch.FACTS.clear()
                        with self.subTest(name=name, level=level):
                            with patch.object(carmesh, "load", side_effect=AssertionError("decoded a model")):
                                actual = carmesh.axle_spots(name, header_only=True)
                            self.assertEqual(actual, [a[:3] for a in carmesh.axles(name)])
        self.assertTrue(seen)
        print("Checked", len(seen), "vehicle and model pairs")


if __name__ == "__main__":
    unittest.main()
