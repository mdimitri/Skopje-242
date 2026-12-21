"""Skopje 242 renderer selection is fixed for the lifetime of a GL context."""
import os
from pathlib import Path

import settings

ACTIVE = os.environ.get("SK242_RENDERER", "").upper()
if ACTIVE not in settings.RENDERERS:
    ACTIVE = settings.RENDERERS[settings.Settings()["renderer"]]
ENABLED = ACTIVE == "V2"


def shader(name):
    return (Path(__file__).parent / "shaders" / name).read_text(encoding="utf-8")
