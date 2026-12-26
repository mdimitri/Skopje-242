"""Shared, lazily started city workers. One private pipe per process keeps failed jobs isolated."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
import itertools
import multiprocessing as mp
import os
import sys
import threading


def _worker(pipe, slot):
    # The world snapshot is a large acyclic graph. Avoid scanning it on
    # every collection while this short-lived process builds its pages.
    import gc
    import cpusched
    cpusched.game(loading_slot=slot)
    # The parallelism is across pages. Avoid a full BLAS team per process.
    for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[name] = "1"
    gc.disable()
    completed_jobs = 0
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
            completed_jobs += 1
            if completed_jobs % 32 == 0:
                gc.collect()  # release transient geometry cycles during long city bakes


def worker_limit(memory_mb=1024):
    """Allow for a world snapshot, spatial indexes and paving scratch per worker."""
    count = getattr(os, "process_cpu_count", os.cpu_count)() or 1
    if sys.platform == 'win32':
        import ctypes
        kernel = ctypes.WinDLL("kernel32")
        mask, system = ctypes.c_size_t(), ctypes.c_size_t()
        if kernel.GetProcessAffinityMask(ctypes.c_void_p(-1), ctypes.byref(mask), ctypes.byref(system)) and mask.value:
            count = min(count, mask.value.bit_count())

        class Memory(ctypes.Structure):
            _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong),
                        ('total', ctypes.c_uint64), ('available', ctypes.c_uint64),
                        ('commit', ctypes.c_uint64), ('free_commit', ctypes.c_uint64),
                        ('remaining', ctypes.c_uint64 * 3)]
        memory = Memory()
        memory.size = ctypes.sizeof(memory)
        if kernel.GlobalMemoryStatusEx(ctypes.byref(memory)):
            available = min(memory.available, memory.free_commit) // 2**20
            count = min(count, max(1, (available - 1536) // memory_mb))
    return count


@contextmanager
def workers(limit=None):
    count = worker_limit() if limit is None else min(limit, os.cpu_count() or 1)
    if count < 2 or getattr(sys, 'frozen', False):
        yield None
        return
    ctx = mp.get_context('spawn')
    local = threading.local()
    children = []
    slots = itertools.cycle(range(count))

    def run(fn, args):
        # Each dispatcher owns a single process and can block on its pipe
        # without holding up results from any other worker.
        try:
            if not hasattr(local, 'pipe'):
                reader, writer = ctx.Pipe()
                with writer:
                    proc = ctx.Process(target=_worker, args=(writer, next(slots)))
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
            yield threads, run, count
    finally:
        if script is not None:
            main.__file__ = script
        for pipe, proc in children:
            pipe.close()
        for pipe, proc in children:
            proc.join()


def completed(pool, fn, jobs, limit=None):
    """Refill a small window as results arrive, so one producer cannot queue the whole city."""
    if pool is None:
        for args in jobs:
            yield fn(*args)
        return
    threads, run, count = pool
    limit = min(limit or count * 2, count * 2)
    jobs = iter(jobs)
    pending = set()
    try:
        while True:
            while len(pending) < limit:
                args = next(jobs, None)
                if args is None:
                    break
                pending.add(threads.submit(run, fn, args))
            if not pending:
                return
            ready, pending = wait(pending, return_when=FIRST_COMPLETED)
            for future in ready:
                yield future.result()
    finally:
        # Keep the snapshot alive until every reader has closed it, including on failure.
        for future in pending:
            future.cancel()
        wait(pending)
