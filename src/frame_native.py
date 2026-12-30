"""Optional compiled frame loops. The Python paths remain available for other ABIs and comparison.

The extension holds compiled copies of selected simulation, visibility, motion and rendering functions. _frame.json (written by
tools/build_frame.py) records what it was built from. A copy that no longer matches its source is not used, and one that fails
while the game runs is swapped back for the Python function: both only cost speed."""
import hashlib
import inspect
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, "frozen", False)                  # a packaged game: one build, no sources to compare


notes = []                                              # main.py copies these to logs/game.log


def note(text):
    notes.append("[native] " + text)
    print(notes[-1], flush=True)


def digest(text):
    return hashlib.sha1("\n".join(line.rstrip() for line in text.strip().splitlines()).encode("utf-8")).hexdigest()


def read_manifest(path=os.path.join(HERE, "_frame.json")):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def matches(manifest, binary, pyx=os.path.join(HERE, "_frame.pyx")):
    """The binary is the one the manifest describes, and it was built from this _frame.pyx."""
    try:
        with open(binary, "rb") as f:
            same = hashlib.sha1(f.read()).hexdigest() == manifest.get("binary")
        with open(pyx, encoding="utf-8") as f:
            return same and digest(f.read()) == manifest.get("pyx")
    except OSError:
        return False


kernels = None
manifest = {}
if os.environ.get("SK242_NATIVE", "1") != "0":
    try:
        import _frame as kernels
    except ModuleNotFoundError:
        pass                                            # no build for this system
    except Exception as e:  # noqa: BLE001 - a damaged or half-copied file
        note(f"_frame could not be loaded ({e!r}), using Python")
    if kernels and not FROZEN:
        manifest = read_manifest()
        if not matches(manifest, kernels.__file__):
            note("_frame does not match _frame.json or _frame.pyx, using Python; run tools/build_frame.py")
            kernels = None



class ActorView:
    """Reference view of one post-simulation snapshot. Shadows have their own culling volume."""
    def __init__(self, cars, bodies, peds):
        self.groups = tuple(map(tuple, (cars, bodies, peds)))
        self.transforms = {}

    def casters(self, x, z):
        return tuple([a for a in group if (a.x-x)**2+(a.y-z)**2 <= radius**2]
                     for group, radius in zip(self.groups, (150., 150., 110.)))

    def visible(self, rect, fr, hidden, far2, ground):
        result = [], [], []
        cx, cz = (rect[0]+rect[2])*.5, (rect[1]+rect[3])*.5
        for kind, group in enumerate(self.groups):
            for actor in group:
                x, z = actor.x, actor.y
                if not (rect[0]-6. < x < rect[2]+6. and rect[1]-6. < z < rect[3]+6.):
                    continue
                if kind == 2 and (x-cx)**2+(z-cz)**2 >= far2:
                    if actor.mode not in ("dead", "ko", "fight") and actor.down_t <= 0.:
                        continue
                y = actor.az if kind == 1 else getattr(actor, "gz", None)
                if y is None or not math.isfinite(y):
                    y = ground(x,z)
                if fr is None or (kind == 1 and actor is hidden) or fr.sphere(x,y+2.,z,10.):
                    result[kind].append((actor, y))
        return result


def actor_view(sim):
    job = getattr(getattr(sim, "pajak", None), "job", None)
    bodies = sim.bodies
    if job and job.working and job.car not in bodies:
        bodies = [*bodies, job.car]
    cls = kernels.ActorView if kernels else ActorView
    return cls(sim.traffic.cars, bodies, sim.peds.list)


# Bind the renderer only in processes that actually load raylib.
driver = None


def bind_graphics(rl):
    global driver
    if kernels and driver is None and hasattr(kernels, "Draw"):
        ffi = rl.ffi
        if [ffi.sizeof(t) for t in ("Mesh","Material","Shader","Matrix")] == [120,40,16,64]:
            driver = kernels.Draw(rl)
    return driver


_installed = []                                         # (owner, compiled function, Python function)


def install(module, *classes, group=None):
    """Put the compiled functions of `module` (methods of `cls`) in place, unless their source changed since the build."""
    key = module.__name__.rpartition(".")[2]
    if group:
        key += "_" + group
    if not kernels or key not in kernels.FUNCTIONS:
        return False
    funcs = manifest.get("functions", {}).get(key, {})
    pairs, stale = [], []
    for name in funcs or kernels.FUNCTIONS[key]:
        owner = next((cls for cls in classes if name in vars(cls)),module)
        python = vars(owner).get(name)
        if not FROZEN and (python is None or digest(inspect.getsource(python)) != funcs.get(name)):
            stale.append(name)
        pairs.append((owner, name, python))
    if stale:
        note(f"{key}.py changed since _frame was built ({', '.join(stale)}), using Python; run tools/build_frame.py")
        return False
    getattr(kernels, "install_" + key)(module)
    _installed.extend((owner, vars(owner)[name], python) for owner, name, python in pairs)
    return True


def failed(error):
    """After an exception that passed through a compiled function: back to the Python ones for the rest of the session.
    True when that changed anything."""
    tb, native = error.__traceback__, False
    while tb is not None:
        native = native or tb.tb_frame.f_code.co_filename.replace("\\", "/").endswith("_frame.pyx")
        tb = tb.tb_next
    if not (_installed and (native or "_frame." in str(error))):
        return False
    for owner, compiled, python in _installed:
        for name, value in list(vars(owner).items()):   # by identity: wrappers keep a second name for the function they wrap
            if value is compiled:
                setattr(owner, name, python)
    _installed.clear()
    note("a compiled function failed, continuing in Python")
    return True
