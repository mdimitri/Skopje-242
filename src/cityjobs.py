"""Shared, lazily started city workers. One private pipe per process keeps failed jobs isolated."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
import multiprocessing as mp
import os
import sys
import threading


def _worker(pipe):
    # The world snapshot is a large acyclic graph. Avoid scanning it on
    # every collection while this short-lived process builds its pages.
    import gc
    import cpusched
    cpusched.thread_priority(-1)
    gc.disable()
    with pipe:
        while True:
            try:
                fn, args = pipe.recv()
            except EOFError:
                return
            try:
                value = fn(*args)
            except Exception as exc:
                pipe.send((False, exc))
            else:
                pipe.send((True, value))
                del value


def page_limit():
    """Allow for a world snapshot, spatial indexes and paving scratch per worker."""
    if sys.platform == 'win32':
        import ctypes
        class Memory(ctypes.Structure):
            _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong),
                        ('total', ctypes.c_uint64), ('available', ctypes.c_uint64),
                        ('remaining', ctypes.c_uint64 * 5)]
        memory = Memory()
        memory.size = ctypes.sizeof(memory)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
            return min(16, max(1, (memory.available // 2**20 - 1536) // 1024))
    return 16


@contextmanager
def workers(limit=16):
    count = min(limit, (os.cpu_count() or 2) - 1)
    if count < 2 or getattr(sys, 'frozen', False):
        yield None
        return
    ctx = mp.get_context('spawn')
    local = threading.local()
    children = []

    def run(fn, args):
        # Each dispatcher owns a single process and can block on its pipe
        # without holding up results from any other worker.
        try:
            if not hasattr(local, 'pipe'):
                reader, writer = ctx.Pipe()
                with writer:
                    proc = ctx.Process(target=_worker, args=(writer,))
                    proc.start()
                children.append((reader, proc))
                local.pipe = reader
            local.pipe.send((fn, args))
            ok, value = local.pipe.recv()
        except (EOFError, OSError) as exc:
            print(f'[load] retrying interrupted job locally: {exc}')
            if hasattr(local, 'pipe'):
                local.pipe.close()
                del local.pipe
            return fn(*args)
        if not ok:
            raise value
        return value

    # Spawned processes must never re-run the game entry point.
    main = sys.modules['__main__']
    script = vars(main).pop('__file__', None)
    try:
        with ThreadPoolExecutor(count, 'city') as threads:
            yield lambda fn, args: threads.submit(run, fn, args)
    finally:
        if script is not None:
            main.__file__ = script
        for pipe, proc in children:
            pipe.close()
        for pipe, proc in children:
            proc.join()


def completed(pool, fn, jobs, limit=24):
    """Refill a small window as results arrive, so one producer cannot queue the whole city."""
    if pool is None:
        for args in jobs:
            yield fn(*args)
        return
    jobs = iter(jobs)
    pending = set()
    while True:
        while len(pending) < limit:
            args = next(jobs, None)
            if args is None:
                break
            pending.add(pool(fn, args))
        if not pending:
            return
        ready, pending = wait(pending, return_when=FIRST_COMPLETED)
        for future in ready:
            yield future.result()
