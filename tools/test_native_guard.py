"""An out-of-date or failing compiled extension must cost speed only, and one broken part must not stop the game.
Uses a fake extension, so it runs on every system."""
import ast
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import frame_native  # noqa: E402


def compiled(module, code):
    """Functions whose tracebacks look like the extension's."""
    scope = {}
    exec(compile(code, "tmp/_frame.pyx", "exec"), scope)
    return SimpleNamespace(FUNCTIONS={"game_part": ["draw", "helper"]}, install_game_part=lambda m: (
        setattr(m.City, "draw", scope["draw"]), setattr(m, "helper", scope["helper"])))


def load(folder, code, name="game_part"):
    (folder / f"{name}.py").write_text(code, encoding="utf-8")
    sys.modules.pop(name, None)
    import importlib
    import linecache
    importlib.invalidate_caches()
    linecache.clearcache()
    return importlib.import_module(name)


PART = "class City:\n    def draw(self, a, extra=()):\n        return 'python'\n\n\ndef helper():\n    return 'python'\n"
NATIVE = "def draw(self, a):\n    if a: raise ValueError(a)\n    return 'compiled'\ndef helper():\n    return 'compiled'\n"


def install():
    digest = frame_native.digest
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        sys.path.insert(0, tmp)
        sys.dont_write_bytecode = True
        part = load(folder, PART)
        built = {"draw": digest("def draw(self, a, extra=()):\n        return 'python'"), "helper": digest("def helper():\n    return 'python'")}
        frame_native.kernels = compiled(part, NATIVE)
        frame_native.manifest = {"functions": {"game_part": built}}
        assert frame_native.install(part, part.City)
        wrapped = part.City.passed = part.City.draw                      # as Renderer._ped_pass does
        assert part.City().draw(0) == part.helper() == "compiled" and wrapped is part.City.passed
        for call in (lambda: part.City().draw(1), lambda: part.City().draw(0, ["cook"])):   # its own error, and the 2026-12-29 call
            frame_native._installed.clear()
            load(folder, PART)
            part = sys.modules["game_part"]
            assert frame_native.install(part, part.City)
            part.City.passed = part.City.draw
            try:
                call()
            except (ValueError, TypeError) as e:
                error = e
            if isinstance(error, TypeError):
                error = TypeError("_frame._actors() takes exactly 4 positional arguments (5 given)")
            assert frame_native.failed(error)
            assert part.City().draw(1, ["cook"]) == part.City().passed(1) == part.helper() == "python"
            assert not frame_native.failed(error)
        assert not frame_native.failed(ValueError("elsewhere"))

        part = load(folder, PART.replace("return 'python'\n\n", "return 'newer'\n\n"))
        assert not frame_native.install(part, part.City)                 # edited after the build
        assert part.City().draw(0) == "newer" and part.helper() == "python"
        frame_native.manifest = {}
        assert not frame_native.install(part, part.City)                 # no record of the build
        sys.path.remove(tmp)


def files():
    import hashlib
    with tempfile.TemporaryDirectory() as tmp:
        binary, pyx = Path(tmp) / "_frame.pyd", Path(tmp) / "_frame.pyx"
        binary.write_bytes(b"code")
        pyx.write_bytes(b"def a():\r\n    pass\r\n")
        built = {"binary": hashlib.sha1(b"code").hexdigest(), "pyx": frame_native.digest("def a():\n    pass\n")}
        assert frame_native.matches(built, binary, pyx)                  # line endings do not count
        pyx.write_text("def b():\n    pass\n")
        assert not frame_native.matches(built, binary, pyx)
        assert not frame_native.matches(built, Path(tmp) / "missing", pyx)
        (Path(tmp) / "_frame.json").write_text(json.dumps(built)[:-5])
        assert frame_native.read_manifest(Path(tmp) / "_frame.json") == {}


def guard():
    """Guard, Off and optional, taken from main.py without starting the game."""
    import time
    import traceback
    tree = ast.parse((ROOT / "src" / "main.py").read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if getattr(n, "name", "") in ("Guard", "Off", "optional")]
    clock = [0.0]
    scope = {"time": SimpleNamespace(perf_counter=time.perf_counter, monotonic=lambda: clock[0]), "traceback": traceback,
             "log": lambda *_: None, "TXT": lambda key: key, "frame_native": frame_native}
    exec(compile(tree, "main.py", "exec"), scope)
    broken = [True]

    def work():
        if broken[0]:
            raise ValueError
        return 7
    g = scope["Guard"](lambda m: None)
    for name in ("render", "markets"):
        broken[0] = True
        for _ in range(8):
            assert g.run(name, work) is None
        assert name in g.disabled
        broken[0] = False
        assert g.run(name, work) is None                                 # waiting
        clock[0] += 1.1
        assert g.run(name, work) == (7 if name == "render" else None)    # the city comes back, an extra stays off
        assert (name in g.disabled) == (name == "markets")

    def fails():
        raise KeyError("data")
    off = scope["optional"]("works", fails, nearest=lambda x, y: 1e9)
    assert not off and not off.update(1) and len(off.stops) == 0 and off.nearest(0, 0) == 1e9
    assert sum(len(v) for v in off.hubs.values()) == 0
    assert scope["optional"]("works", lambda: 3) == 3


if __name__ == "__main__":
    install()
    files()
    guard()
    print("PASS stale and failing compiled code, broken parts, missing extras")
