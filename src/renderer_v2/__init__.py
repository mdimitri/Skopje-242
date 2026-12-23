"""Skopje 242 renderer shader loader."""
from pathlib import Path

ACTIVE = "V2"
ENABLED = True


def shader(name):
    root = Path(__file__).parent / "shaders"
    code = (root/name).read_text(encoding="utf-8")
    if name == "shadows.glsl":
        code = (root/"cloud_density.glsl").read_text(encoding="utf-8") + "\n" + code
    return code
