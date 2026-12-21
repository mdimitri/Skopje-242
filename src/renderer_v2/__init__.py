"""Skopje 242 renderer selection is fixed for the lifetime of a GL context."""
import os
from pathlib import Path

import settings

ACTIVE = os.environ.get("SK242_RENDERER", "").upper()
if ACTIVE not in settings.RENDERERS:
    ACTIVE = settings.RENDERERS[settings.Settings()["renderer"]]
ENABLED = ACTIVE == "V2"


def shader(name):
    root = Path(__file__).parent / "shaders"
    code = (root/name).read_text(encoding="utf-8")
    if name == "shadows.glsl":
        code = (root/"cloud_density.glsl").read_text(encoding="utf-8") + "\n" + code
    return code
