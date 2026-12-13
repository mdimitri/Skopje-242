"""Results of slow start-up steps, kept next to the baked world (<world>/start_<name>.pkl) so every later start only reads them.

A file is used only when it was made from the same world (its manifest), by the same code (the functions named by the caller:
their bytecode and constants) and with the same extra inputs; anything else is computed again and saved.  The files can be
deleted at any time."""
import hashlib
import io
import os
import pickle
import re
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _code(h, code):
    h.update(code.co_code)
    h.update(repr(code.co_names).encode())
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            _code(h, c)
        else:
            h.update(repr(sorted(c, key=repr) if isinstance(c, frozenset) else c).encode())


def code_key(*objs):
    """Digest of functions / whole classes: changes when what they do changes, not when a line moves."""
    h = hashlib.sha1()
    for o in objs:
        for f in ([v for _, v in sorted(vars(o).items())] if isinstance(o, type) else (o,)):
            f = getattr(f, "__func__", f)
            if isinstance(f, types.FunctionType):
                _code(h, f.__code__)
            elif isinstance(f, (int, float, str, tuple)):
                h.update(repr(f).encode())
    return h.hexdigest()


def loads(raw):
    """pickle.loads that lets other threads run: the C unpickler holds the interpreter lock to the end of the data, and the
    loading screen stood still for it; here it comes back to Python for every 64 KB frame."""
    f = io.BytesIO(raw)

    class Reader:
        def read(self, n):
            return f.read(n)

        def readline(self):
            return f.readline()

        def readinto(self, b):
            return f.readinto(b)
    return pickle.load(Reader())


def cached(world, name, funcs, build, extra=None):
    """build() or its saved result.  `funcs`: the code the result depends on; `extra`: other inputs (picklable, comparable)."""
    sig = world.manifest_sig() if hasattr(world, "manifest_sig") else None
    if not sig:
        return build()
    return _cached(os.path.join(world.path, f"start_{name}.pkl"), name, (hashlib.sha1(sig).hexdigest(), code_key(*funcs), extra), build)


def cached_art(name, funcs, build, extra=None):
    """The same for things that do not depend on the world (data/cache/start_<name>.pkl)."""
    return _cached(os.path.join(ROOT, "data", "cache", f"start_{name}.pkl"), name, (code_key(*funcs), extra), build)


def source_key(module):
    """Digest of a module's source and of every game module it imports at the top, all the way down."""
    h, todo, seen = hashlib.sha1(), [module], {module}
    src = os.path.dirname(os.path.abspath(__file__))
    while todo:
        try:
            with open(os.path.join(src, todo.pop() + ".py"), "rb") as f:
                raw = f.read()
        except OSError:                                      # a library
            continue
        h.update(raw)
        for m in sorted({m.decode() for m in re.findall(rb"^(?:import|from) (\w+)", raw, re.M)} - seen):
            seen.add(m)
            todo.append(m)
    return h.hexdigest()


def folder_key(*folders):
    """Names, sizes and times of the files in asset folders."""
    h = hashlib.sha1()
    for d in folders:
        if os.path.isdir(d):
            h.update(repr(sorted((e.name, e.stat().st_size, e.stat().st_mtime_ns) for e in os.scandir(d))).encode())
    return h.hexdigest()


def save_arrays(name, key, data):
    """Keep `data` (containers of numpy arrays) so that load_arrays() can read them all in one go."""
    path = os.path.join(ROOT, "data", "cache", f"start_{name}.bin")
    bufs = []
    body = pickle.dumps(data, 5, buffer_callback=bufs.append)
    raw = [b.raw() for b in bufs]
    head = pickle.dumps((key, [len(r) for r in raw], body), 5)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(len(head).to_bytes(8, "little") + head)
            for r in raw:
                f.write(bytes(-f.tell() % 16))
                f.write(r)
        os.replace(tmp, path)
    except OSError as e:                                     # not saved: made again next time
        print(f"[startcache] {name} not saved: {e}")


def load_arrays(name, key):
    """What save_arrays kept under the same key (read-only arrays), or None."""
    if os.environ.get("SK242_STARTCACHE") == "0":
        return None
    try:
        with open(os.path.join(ROOT, "data", "cache", f"start_{name}.bin"), "rb") as f:
            n = int.from_bytes(f.read(8), "little")
            have, sizes, body = pickle.loads(f.read(n))
            if have != key:
                return None
            view = memoryview(f.read())
        at, bufs = 8 + n, []
        for s in sizes:
            at += -at % 16
            bufs.append(view[at - 8 - n:at - 8 - n + s])
            at += s
        return pickle.loads(body, buffers=bufs)
    except Exception:  # noqa: BLE001 - missing or damaged: made again
        return None


def _cached(path, name, key, build):
    if os.environ.get("SK242_STARTCACHE") == "0":
        return build()
    try:
        with open(path, "rb") as f:
            raw = f.read()
        head = pickle.loads(raw)                             # the file is two pickles: the key, then the data
        if head == key:
            return loads(raw[len(pickle.dumps(key, pickle.HIGHEST_PROTOCOL)):])
    except Exception:  # noqa: BLE001 - missing or damaged: made again
        pass
    t = time.perf_counter()
    data = build()
    tmp = f"{path}.{os.getpid()}.tmp"                        # the traffic workers may be saving the same file
    try:
        with open(tmp, "wb") as f:
            f.write(pickle.dumps(key, pickle.HIGHEST_PROTOCOL))
            pickle.dump(data, f, pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)
        print(f"[startcache] {name}: made in {time.perf_counter() - t:.1f} s and saved")
    except Exception as e:  # noqa: BLE001 - not saved (read-only folder, file in use): slow again next time, nothing else
        print(f"[startcache] {name} not saved: {e}")
        try:
            os.remove(tmp)
        except OSError:
            pass
    return data
