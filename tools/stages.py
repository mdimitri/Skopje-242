"""Incremental world build: tools/build_world.py main() is cut into stages (the `stage("name", data=(...))` marker
statements); every stage has a fingerprint and its results are cached, so a launch re-runs only the stages from the first
changed one on.

fingerprint(stage) = hash(the stage's code, the helper functions / constants / tool modules that code uses (found by name),
the data files it reads).  A stage is reused when its fingerprint is unchanged AND the digest of its input (everything the
stages before it left behind: variables + geometry) is the same as when it was cached.  So an edit re-runs that stage, and a
later stage only when the edit really changed what reaches it ("early cutoff"): a roads edit that leaves the buildings' inputs
untouched does not rebuild the buildings.
Cache (<world>.stages/): <stage>.state.pkl = the variables the stage changed, <stage>.mesh.pkl = the geometry it emitted,
stages.json = fingerprint + input / output digest of every stage.  The final write of the world (stage "write") always runs,
from the cached mesh layers.

Comment / layout edits do not count (code is hashed through ast.unparse).  build_world.VERSION is NOT part of the
fingerprints (it is the game's compatibility number: a bump alone only re-writes the world from the cache); to force a rebuild
set SK242_REBUILD_FROM=<stage name> (that stage and everything after it).
"""
import ast
import glob
import hashlib
import importlib
import json
import os
import pickle
import shutil
import sys
import time
import types

from progress import frac, phase

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FORMAT = 3                                    # layout of the cache itself
# module-level lists the tool modules fill while building; later code reads them, so they travel with the snapshots
MODSTATE = (("furniture", "SIGNALS"), ("furniture", "STOPS"), ("construction", "LOTS"), ("monument", "BRIDGE_PTS"))
SOURCE = os.path.join(HERE, "build_world.py")


def _md5(*parts):
    h = hashlib.md5()
    for p in parts:
        h.update(p if isinstance(p, bytes) else str(p).encode("utf-8"))
        h.update(b"\0")
    return h.hexdigest()


def _unparse(node):
    return ast.unparse(node)


# ------------------------------------------------------------------------------------------------ the stage layout
def _marker(stmt):
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) and getattr(stmt.value.func, "id", "") == "stage":
        c = stmt.value
        kw = {k.arg: ast.literal_eval(k.value) for k in c.keywords}
        return ast.literal_eval(c.args[0]), kw
    return None


def layout(path=SOURCE):
    """-> (tree, prelude, hoisted, stages): prelude = statements of main() before the first marker, hoisted = its top-level
    defs / classes (run every time, they are cheap and later stages call them), stages = [(name, kw, [stmts])]."""
    tree = ast.parse(open(path, encoding="utf-8").read(), path)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    prelude, hoisted, stages = [], [], []
    for st in main.body:
        m = _marker(st)
        if m:
            if m[1].get("join") and stages:                       # a quick step: part of the stage before it (one snapshot)
                kw = stages[-1][1]
                for k in ("data", "mods", "files"):
                    if m[1].get(k):
                        kw[k] = tuple(dict.fromkeys((*kw.get(k, ()), *m[1][k])))
            else:
                stages.append((m[0], dict(m[1]), []))
        elif isinstance(st, (ast.FunctionDef, ast.ClassDef)):
            hoisted.append(st)
        else:
            (stages[-1][2] if stages else prelude).append(st)
    return tree, prelude, hoisted, stages


# ------------------------------------------------------------------------------------------------ code fingerprints
class _Code:
    def __init__(self, tree, hoisted):
        self.defs = {}                                    # name -> unparsed source of every top-level def / constant
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name != "main":
                self.defs[n.name] = n
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    for q in ast.walk(t):
                        if isinstance(q, ast.Name):
                            self.defs[q.id] = n
        for n in hoisted:
            self.defs[n.name] = n
        self.mods = {}

    @staticmethod
    def _names(node):
        out = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
        for n in ast.walk(node):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "__import__" and n.args and isinstance(n.args[0], ast.Constant):
                out.add("import:" + str(n.args[0].value))
            elif isinstance(n, ast.Import):
                out |= {"import:" + a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                out.add("import:" + n.module)
        return out

    def module(self, name, seen):
        """Fingerprint parts of a local tool module (tools/ or src/) and, recursively, the local modules it imports."""
        if name in seen or name == "build_world":          # build_world itself: its used defs are hashed by name already
            return []
        seen.add(name)
        for d in ("tools", "src"):
            p = os.path.join(ROOT, d, *name.split(".")) + ".py"
            if os.path.exists(p):
                break
        else:
            return []
        if p not in self.mods:
            raw = open(p, encoding="utf-8").read()
            try:
                t = ast.parse(raw)
                submodules = [n[7:] for n in self._names(t) if n.startswith("import:")]
                package = name.rpartition(".")[0]
                if package:
                    submodules += [package + "." + n.module for n in ast.walk(t)
                                   if isinstance(n, ast.ImportFrom) and n.level == 1 and n.module]
                self.mods[p] = (_unparse(t), submodules)
            except SyntaxError:
                self.mods[p] = (raw, [])
        text, subs = self.mods[p]
        parts = [name, text]
        for s in sorted(subs):
            parts += self.module(s, seen)
        if name == "texts":                               # src/texts.py reads text/*.txt
            for f in sorted(glob.glob(os.path.join(ROOT, "text", "*"))):
                parts += [os.path.basename(f), open(f, "rb").read()]
        return parts

    def of(self, stmts, extra=()):
        """Everything the statements depend on, as a list of hashable parts."""
        parts, todo, done, mods, defs = [_unparse(s) for s in stmts], set(), set(), set(), {}
        for s in stmts:
            todo |= self._names(s)
        while todo:
            n = todo.pop()
            if n in done:
                continue
            done.add(n)
            if n.startswith("import:"):
                mods.add(n[7:])
            elif n in self.defs:
                node = self.defs[n]
                defs[n] = _unparse(node)
                todo |= self._names(node)
        parts += [defs[n] for n in sorted(defs)]            # sets iterate in a different order every run: sort
        seen = set()
        for m in sorted(mods) + list(extra):
            parts += self.module(m, seen)
        return parts


def _data_parts(names, src, extras):
    parts = []
    for n in names:
        if n == "elements":                               # every OSM json that is not a side list read by a stage of its own
            files = [f for f in sorted(glob.glob(os.path.join(src, "*.json"))) if os.path.basename(f) not in extras]
        else:
            files = [os.path.join(src, n)]
        for f in files:
            try:
                parts += [os.path.basename(f), _md5(open(f, "rb").read())]
            except OSError:
                parts += [os.path.basename(f), "missing"]
    return parts


def _stat_key(src, path, version):
    """Sizes and times of everything a fingerprint can read (the build tools, the game code they import, the OSM data folder)."""
    import glob
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files = sorted(glob.glob(os.path.join(root, "tools", "*.py")) + glob.glob(os.path.join(root, "src", "*.py"))
                   + glob.glob(os.path.join(root, "tools", "roadvault", "*.py"))
                   + glob.glob(os.path.join(root, "tools", "roadvault", "*.json"))
                   + [os.path.join(src, f) for f in (os.listdir(src) if os.path.isdir(src) else ())])
    out = [FORMAT, os.path.abspath(path), os.path.abspath(src)]
    for f in files:
        try:
            st = os.stat(f)
            out.append(f"{f}|{st.st_size}|{st.st_mtime_ns}")
        except OSError:
            out.append(f + "|-")
    return _md5(*out)


_FP_MEMO = {}


def fingerprints(src, path=SOURCE, version=None):
    """-> [(stage name, fingerprint)] for a world built from `src` with the tools as they are now.  Hashing the stage code takes
    ~5 s, so the result is kept (in memory and in data/cache/stage_fp.json) until a tool, game or OSM file changes."""
    key = _stat_key(src, path, version)
    if key in _FP_MEMO:
        return _FP_MEMO[key]
    cf = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cache", "stage_fp.json")
    try:
        d = json.load(open(cf, encoding="utf-8"))
        if d.get("key") == key:
            _FP_MEMO[key] = [tuple(x) for x in d["fps"]]
            return _FP_MEMO[key]
    except Exception:  # noqa: BLE001 - no / old cache
        pass
    out = _fingerprints(src, path, version)
    _FP_MEMO[key] = out
    try:
        os.makedirs(os.path.dirname(cf), exist_ok=True)
        with open(cf + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"key": key, "fps": out}, f)
        os.replace(cf + ".tmp", cf)
    except OSError:
        pass
    return out


def _fingerprints(src, path=SOURCE, version=None):
    tree, prelude, hoisted, stages = layout(path)
    code = _Code(tree, hoisted)
    extras = {n for _, kw, _ in stages for n in kw.get("data", ()) if n.endswith(".json")}
    out = []
    for name, kw, stmts in stages:
        parts = code.of(stmts + (prelude if not out else []), kw.get("mods", ())) + _data_parts(kw.get("data", ()), src, extras)
        parts += _data_parts(kw.get("files", ()), ROOT, ())
        out.append((name, _md5("fmt", FORMAT, name, *parts)))
    return out


def world_version(path=SOURCE):
    """build_world.VERSION (read from the source: importing build_world needs numpy / PIL)."""
    for n in ast.parse(open(path, encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "VERSION" for t in n.targets):
            return ast.literal_eval(n.value)


def is_stale(world, src, version=None):
    """True when `world` (a built directory) no longer matches the tools and data (stage by stage)."""
    version = version or world_version()
    try:
        man = json.load(open(os.path.join(world, "manifest.json")))
        if man.get("version") != version or not man.get("stages"):
            return True
        have = man["stages"]
        return any(have.get(n) != fp for n, fp in fingerprints(src, version=version) if n != "write")
    except Exception:  # noqa: BLE001 - unreadable = rebuild
        return True


def stale_stages(world, src, version=None):
    """Names of the stages whose own code / data changed (for the log; later ones run only if their input changes too)."""
    version = version or world_version()
    try:
        have = json.load(open(os.path.join(world, "manifest.json"))).get("stages") or {}
    except Exception:  # noqa: BLE001
        have = {}
    fps = [(n, fp) for n, fp in fingerprints(src, version=version) if n != "write"]
    return [n for n, fp in fps if have.get(n) != fp]


# ------------------------------------------------------------------------------------------------ the cache
def _skip(v):
    return isinstance(v, (types.ModuleType, types.FunctionType, types.BuiltinFunctionType, types.MethodType, type, types.GeneratorType))


class _Ticker:
    """A file-like sink for pickle: hashes and/or writes what it gets and moves the loading bar from lo to hi as the bytes
    come (est = the expected size), so pickling a big variable never freezes the bar."""

    def __init__(self, lo, hi, est, f=None, sub="saving"):
        self.h, self.f, self.n = hashlib.sha1(), f, 0
        self.lo, self.hi, self.est, self.sub = lo, hi, max(1, est), sub

    def write(self, b):
        self.n += memoryview(b).nbytes                    # (protocol 5 hands big buffers over as PickleBuffer)
        if self.f is None:
            self.h.update(b)
        else:
            self.f.write(b)
        frac(self.lo + (self.hi - self.lo) * min(1.0, self.n / self.est), self.sub)
        return memoryview(b).nbytes


class _CanonPickler(pickle.Pickler):
    """Pickles sets in sorted order, so the digest of a set does not depend on its (hash-dependent) iteration order: the same
    data digests the same after a reload."""

    def reducer_override(self, obj):
        if type(obj) in (set, frozenset):
            try:
                items = sorted(obj)
            except TypeError:
                items = sorted(obj, key=repr)
            return type(obj), (items,)
        return NotImplemented


class _State:
    """Digest of every picklable variable, so a stage's changes (also in-place ones) can be found."""

    def __init__(self):
        self.known = {}
        self.size = {}                                    # pickled bytes of each variable last time (progress estimates)
        self.unpicklable = set()

    def diff(self, ns, skip=(), lo=0.0, hi=1.0):
        changed, gone = {}, [n for n in self.known if n not in ns]
        for n in gone:
            del self.known[n]
        todo = [(n, v) for n, v in list(ns.items()) if not (n.startswith("__") or n in skip or _skip(v))]
        tot = sum(self.size.get(n, 1 << 20) for n, _ in todo) or 1
        done = 0
        for n, v in todo:
            w = self.size.get(n, 1 << 20)
            t = _Ticker(lo + (hi - lo) * done / tot, lo + (hi - lo) * (done + w) / tot, w, sub="checking what changed")
            done += w
            try:
                _CanonPickler(t, protocol=pickle.HIGHEST_PROTOCOL).dump(v)
            except Exception:  # noqa: BLE001 - e.g. an ImageDraw: the build re-creates those (rebind)
                self.unpicklable.add(n)
                continue
            self.size[n] = t.n
            d = t.h.hexdigest()
            if self.known.get(n) != d:
                self.known[n] = d
                changed[n] = v
        return changed, gone


def _dump(obj, path, lo=None, hi=None, est=1):
    with open(path + ".tmp", "wb") as f:
        pickle.dump(obj, f if lo is None else _Ticker(lo, hi, est, f), protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(path + ".tmp", path)


def run(argv=None):
    """Build the world with stage caching.  Returns normally when the world is written."""
    t_all = time.time()
    tree, prelude, hoisted, stages = layout()
    mod = sys.modules.get("build_world") or sys.modules["__main__"]
    ns = dict(vars(mod))
    modnames = set(ns)                                    # module-level constants / defs: covered by the code fingerprints
    ns["__name__"] = "build_world_staged"

    def go(nodes):
        if nodes:
            exec(compile(ast.Module(body=nodes, type_ignores=[]), SOURCE, "exec"), ns)

    go(hoisted)                                           # defs first: later stages call them whether or not their own stage runs
    go(prelude)                                           # arguments, OSM elements, terrain
    a = ns["a"]
    cache = a.out + ".stages"
    version = ns["VERSION"]
    fps = fingerprints(a.src, version=version)
    names = [n for n, _ in fps]
    force = os.environ.get("SK242_REBUILD_FROM")
    if not force:
        try:
            with open(os.path.join(a.out, "manifest.json"), encoding="utf-8") as f:
                manifest = json.load(f)
            sizes = manifest["sizes"]
            required = ("meta.pkl", "areas.pkl", "roads.pkl", "edges.pkl", "buildings.pkl", "props.pkl",
                        "chunks.pkl", "surf.pkl", "terrain.pkl", "meshes.bin")
            current_fps = {name: fp for name, fp in fps if name != "write"}
            current = (manifest.get("version") == version and manifest.get("stages") == current_fps
                       and all(name in sizes and os.path.getsize(os.path.join(a.out, name)) == int(sizes[name]) for name in required))
        except (OSError, ValueError, TypeError, KeyError):
            current = False
        if current:
            print("[stages] world matches source; skipping geometry rewrite")
            phase("baking compounds")
            import subprocess
            r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "bake_compounds.py"), "--world", a.out, "--src", a.src,
                                "--reuse-from", a.out])
            if r.returncode:
                print("[build] compounds bake failed: the game will place them on first load")
            frac(1.0, "world is current")
            return
    stored = {}
    try:
        stored = json.load(open(os.path.join(cache, "stages.json")))
        if stored.get("format") != FORMAT:
            stored = {}
    except Exception:  # noqa: BLE001
        stored = {}
    have = stored.get("stages", {})
    state = _State()
    state.diff(ns)                                        # baseline: whatever the prelude made needs no snapshot
    modbase = {k: v for k, v in state.known.items() if k in modnames}
    forced = names.index(force) if force in names else len(names)
    os.makedirs(cache, exist_ok=True)
    os.environ["SK242_ROAD_CACHE"] = os.path.join(cache, "roadtiles")      # tools/road_cache.py
    keep = {}

    def save_index():
        with open(os.path.join(cache, "stages.json"), "w") as f:
            json.dump({"format": FORMAT, "stages": keep}, f)

    def digest(layer=None):
        """Digest of everything the stages so far left behind: the variables, plus the geometry (when given)."""
        h = hashlib.sha1()
        for k in sorted(state.known):
            if k in modbase and state.known[k] == modbase[k]:
                continue                                  # a module constant nobody rebound (e.g. VERSION)
            h.update(k.encode() + b"=" + state.known[k].encode() + b";")
        for k in sorted(layer or (), key=str):
            h.update(repr(k).encode())
            for arr in layer[k]:
                h.update(__import__("numpy").ascontiguousarray(arr).data if hasattr(arr, "tobytes") else bytes(arr))
        return h.hexdigest()

    cur = digest()                                        # input of the first stage
    layers = []                                           # mesh layers in stage order: dicts (chunk, material) -> (pos, uv, col)
    reused, ran, did = [], [], False
    for i, (n, fp) in enumerate(fps[:-1]):
        rec = have.get(n, {})
        files = [os.path.join(cache, n + e) for e in (".state.pkl", ".mesh.pkl")]
        ok = i < forced and rec.get("fp") == fp and rec.get("in") == cur and all(os.path.exists(f) for f in files)
        if ok:                                            # same code, same input: restore the cached result
            phase("loading saved stages")
            frac(i / max(1, len(fps) - 1), n)
            d = pickle.load(open(files[0], "rb"))
            ns.update(d["vars"])
            for k, m in d["imports"].items():             # "import roads3d" inside a stage that is not run again
                if k not in ns:
                    ns[k] = importlib.import_module(m)
            for g in d["gone"]:
                ns.pop(g, None)
                state.known.pop(g, None)
            for (m, attr), v in d["mods"].items():
                setattr(importlib.import_module(m), attr, v)
            state.known.update(d["digests"])
            state.size.update(d["sizes"])
            layers.append(pickle.load(open(files[1], "rb")))
            keep[n] = rec
            cur = rec["out"]
            reused.append(n)
            did = True
            print(f"[stages] {n}: reused")
            continue
        print(f"[stages] {n}: " + ("forced" if i >= forced else "code or data changed" if rec.get("fp") != fp else "input changed"
                                     if rec.get("in") != cur else "cache files missing"))
        for f in files:
            try:
                os.remove(f)
            except OSError:
                pass
        keep.pop(n, None)
        save_index()
        if did and "rebind" in ns:
            ns["rebind"](ns)
        ran.append(n)
        __import__("par").start()                         # the workers start while the first stages run
        _, kw, stmts = stages[i]
        t0 = time.time()
        ns["mesh"] = ns["MeshAcc"]()
        go(stmts)
        t1 = time.time()
        phase("saving the stage")                         # snapshot of the stage for the next launch: big, so it reports too
        layer = {}
        d_ = ns["mesh"].d
        items_ = list(d_)
        for j_, k in enumerate(items_):
            if j_ % 64 == 0:
                frac(0.1 * j_ / max(1, len(items_)), "geometry")
            P, U, C = d_.pop(k)                           # pop: the joined copy replaces the pieces instead of doubling the stage's geometry in memory
            layer[k] = (P[0] if len(P) == 1 else __import__("numpy").concatenate(P),
                        U[0] if len(U) == 1 else __import__("numpy").concatenate(U),
                        C[0] if len(C) == 1 else __import__("numpy").concatenate(C))
            del P, U, C
        changed, gone = state.diff(ns, skip=("mesh",), lo=0.1, hi=0.5)
        mods = {}
        for m, attr in MODSTATE:
            if m in sys.modules:
                mods[(m, attr)] = getattr(sys.modules[m], attr, None)
        imports = {k: v.__name__ for k, v in ns.items() if isinstance(v, types.ModuleType) and not k.startswith("__")}
        _dump({"vars": changed, "gone": gone, "mods": mods, "imports": imports,
               "digests": {k: state.known[k] for k in changed}, "sizes": {k: state.size.get(k, 1) for k in changed}},
              files[0], 0.5, 0.7, sum(state.size.get(k, 1) for k in changed))
        _dump(layer, files[1], 0.7, 1.0, sum(a.nbytes for t_ in layer.values() for a in t_ if hasattr(a, "nbytes")))
        layers.append(layer)
        out = digest(layer)
        keep[n] = {"fp": fp, "in": cur, "out": out}
        cur = out
        save_index()
        print(f"[stages] {n}: ran {t1 - t0:.1f}s, cached in {time.time() - t1:.1f}s ({', '.join(sorted(changed)) or 'no changes'})")
    print(f"[stages] reused {len(reused)} of {len(fps) - 1}: {', '.join(reused) or 'nothing'}; ran: {', '.join(ran) or 'nothing'}")
    if did and "rebind" in ns:
        ns["rebind"](ns)

    # the write stage: the merged geometry of every layer, then the code of the stage itself
    merged = ns["MeshAcc"]()
    for layer in layers:
        for k, (p, u, c) in layer.items():
            e = merged.d.setdefault(k, ([], [], []))
            e[0].append(p); e[1].append(u); e[2].append(c)
    ns["mesh"] = merged
    ns["STAGE_FPS"] = {n: fp for n, fp in fps if n != "write"}
    go(stages[-1][2])
    print(f"[stages] done in {time.time() - t_all:.1f}s")
