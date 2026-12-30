"""Procedural car / person models built on spare CPU cores.

The game loop is one Python thread; building a new car model costs ~9 ms and a person ~2-4 ms of pure Python/numpy,
which used to happen inside a frame (two per frame).  Here the vertex arrays are made in worker processes and the game
only uploads the finished arrays (well under a millisecond).  Until a model is ready the renderer keeps showing its
fallback (the plain-paint car, the person's base pose) exactly as it did when the per-frame build budget ran out.

SK242_MODELPOOL=0 turns it off (everything is built in the frame again, as before)."""
from collections import deque
import os
import sys

import modelpages

_EX = None
_PAGES = None
_WORKERS = 0
_ON = os.environ.get("SK242_MODELPOOL", "1") != "0"


_PROXY = {}                                                # gl3d.attach_proxy key -> shadow proxy vertices, kept by each worker


def _with_proxy(key, arrs):
    """The car arrays plus its low-poly shadow proxy: 14-23 ms for a detailed car, made in the frame it used to be a spike."""
    import gl3d
    if not gl3d.PROXY_ON:
        return arrs
    if key not in _PROXY:
        _PROXY[key] = gl3d.shadow_proxy_arrays(arrs[0])
    return (*arrs[:3], _PROXY[key])


def _job(spec):
    import gl3d                                            # the worker imports it once
    kind = spec[0]
    if kind == "counter":
        import marketart
        return marketart.counter(*spec[1:])
    if kind == "groundskeeper":
        import mowart
        return mowart.body(*spec[1:])
    if kind == "ped":
        return gl3d.ped_visual(*spec[1:], with_normals=True)
    if kind == "car":
        return _with_proxy((spec[1], kind), gl3d.car_scene_arrays(spec[1], spec[2]))
    if kind == "carmax":                                   # the car the player drives, and its wheels
        with gl3d.carmesh.detail("max"):
            return (*_with_proxy((spec[1], "car"), gl3d.car_scene_arrays(spec[1], spec[2], player=spec[2] < 0)),
                    gl3d.axle_arrays(spec[1]))
    if kind == "wheels":                                   # ... of a car near the camera, and what the game measures on its model
        name = gl3d.V.IDS[spec[1]]
        return gl3d.axle_arrays(spec[1]), gl3d.carmesh.carsketch.measured(name)
    if kind in ("carhigh", "carlod"):                      # front wheels in the body (straight): one draw call for a car farther off
        with gl3d.carmesh.detail("high" if kind == "carhigh" else "medium"):      # too small on screen to show the detailed mesh
            return _with_proxy((spec[1], kind), gl3d.car_arrays(spec[1], spec[2], (), 0.0, False, False))
    if kind == "trailer":
        return gl3d.trailer_arrays(False, spec[1], spec[2])
    if kind == "carbody":
        with gl3d.carmesh.detail(spec[7]):
            return _with_proxy((spec[1], "body"), gl3d.car_scene_arrays(spec[1], spec[2], spec[3], spec[4], spec[5], spec[6]))
    raise ValueError(spec)


def _warm(eco=False):
    if eco:
        import cpusched
        cpusched.worker()                              # efficiency cores: the frame loop keeps the performance cores
    import gl3d  # noqa: F401
    return True


def _set_eco():
    import cpusched
    cpusched.worker()
    return True


def _watch_parent(storage):
    """A forced Windows exit can leave the pool blocked on its task queue indefinitely."""
    modelpages.attach(storage)
    if os.name == "nt":
        import multiprocessing
        import threading
        parent = multiprocessing.parent_process()

        def wait_for_game():
            parent.join()
            os._exit(0)

        threading.Thread(target=wait_for_game, daemon=True).start()


def start(startup_burst=True):
    """Start the workers (call while loading: a process start must not land inside a frame).
    With startup_burst=True, uses up to 16 full-speed P+E cores during loading; call set_gameplay_mode() after warm_models."""
    global _EX, _WORKERS, _PAGES
    if _EX is not None or not _ON or (getattr(sys, "frozen", False) and not hasattr(sys, "_MEIPASS")):
        return _EX
    try:
        import concurrent.futures as cf
        import multiprocessing as mp
        cap = 16 if startup_burst else 4
        n = max(1, min(cap, (os.cpu_count() or 2) - 2))
        main = sys.modules.get("__main__")
        mf = getattr(main, "__file__", None)
        try:
            if mf is not None:
                del main.__file__                          # spawned workers must not re-run main.py (it opens a window)
            context = mp.get_context("spawn")
            if not startup_burst:
                try:
                    _PAGES = modelpages.Pages(context)
                except (MemoryError, OSError):
                    _PAGES = None
            _EX = cf.ProcessPoolExecutor(n, mp_context=context, initializer=_watch_parent,
                                         initargs=(_PAGES.storage if _PAGES else None,))
            _WORKERS = n
            for _ in range(n):
                _EX.submit(_warm, not startup_burst)       # starts the n workers now and imports gl3d in each
        finally:
            if mf is not None:
                main.__file__ = mf
    except Exception as e:  # noqa: BLE001 - no pool: models are built in the frame as before
        print(f"[modelpool] off: {e}")
        _EX = _PAGES = None
        _WORKERS = 0
    return _EX


def set_gameplay_mode():
    """After splash loading finishes, shrink the startup burst pool to <=4 EcoQoS workers to save RAM and keep P-cores free
    (or start them: a start with all its models saved needs no burst)."""
    global _EX, _WORKERS
    if _EX is None or _WORKERS <= 0:
        start(startup_burst=False)
        return
    target = max(1, min(4, (os.cpu_count() or 2) - 2))
    if _WORKERS > target:
        stop()
        start(startup_burst=False)
        return
    try:
        for _ in range(_WORKERS):
            _EX.submit(_set_eco)
    except Exception:  # noqa: BLE001
        pass


def stop():
    global _EX, _WORKERS, _PAGES
    _PAGES = None
    if _EX is not None:
        try:
            _EX.shutdown(wait=False, cancel_futures=True)
        except Exception:  # noqa: BLE001
            pass
        _EX = None
    _WORKERS = 0


def call(fn, *args):
    """fn(*args) on a worker, waited for by the calling (background) thread; here when there is no pool or it is being replaced."""
    ex = _EX
    if ex is not None:
        try:
            return ex.submit(fn, *args).result()
        except Exception:  # noqa: BLE001 - CancelledError / BrokenProcessPool / the job's own error: try it here
            pass
    return fn(*args)


class Builder:
    """Asks for models by key; ready() hands back the finished arrays (key, (pos, uv, col)) once per frame."""

    def __init__(self, limit=96):
        self.jobs = {}
        self.completed = deque()
        self.limit = limit
        self.failed = set()

    def want(self, key, spec):
        """True when the job is queued (or already running); False when there is no pool or the queue is full."""
        if key in self.jobs:
            return True
        if _EX is None or len(self.jobs) >= self.limit or key in self.failed:
            return False
        try:
            pages = _PAGES
            page = pages.free.popleft() if pages and pages.free else None
            job = (_EX.submit(modelpages.publish, _job, spec, page) if page is not None
                   else _EX.submit(_job, spec))
            self.jobs[key] = job, pages, page
            job.add_done_callback(lambda _, q=self.completed: q.append(key))
        except Exception:  # noqa: BLE001 - pool broken: build in the frame from now on
            stop()
            return False
        return True

    def ready(self):
        out = []
        # Only the main thread consumes notifications. Preserve original
        # request order without taking a lock on every outstanding future.
        if not self.completed:
            return out
        done = {self.completed.popleft() for _ in range(len(self.completed))}
        for key in [k for k in self.jobs if k in done]:
            try:
                job, pages, page = self.jobs.pop(key)
                out.append((key, job.result() if page is None else pages.receive(page, job)))
            except Exception:  # noqa: BLE001
                self.failed.add(key)
        return out
