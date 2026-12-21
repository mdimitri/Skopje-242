"""Skopje 242 renderer selection is fixed for the lifetime of a GL context."""
import os
from pathlib import Path

ENABLED = os.environ.get("SK242_RENDERER") == "v2"


def shader(name):
    return (Path(__file__).parent / "shaders" / name).read_text(encoding="utf-8")
