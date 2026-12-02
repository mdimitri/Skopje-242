"""Game-side import bridge to the optional developer language editor.

Use outside per-frame update paths. The package itself has no runtime dependency
on the game; importing it only adds the project root to the Python path.
"""
import os
import sys

_SRC = os.path.dirname(os.path.abspath(__file__))
_ROOT = getattr(sys, "_MEIPASS", os.path.dirname(_SRC))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from smartEditor import check_batch, check_text, validate_candidate  # noqa: E402

__all__ = ["check_text", "check_batch", "validate_candidate"]
