"""Transport geometry buffers from model processes directly to the upload queue."""
import ctypes
from collections import deque
import pickle
import weakref

PAGE = 1024 * 1024
PAGES = 128
_destination = None


def attach(storage):
    global _destination
    if storage is not None:
        _destination = memoryview(storage).cast("B")


def publish(build, spec, page):
    """Only the worker owning this page can write it, up to future completion."""
    result = build(spec)
    buffers = []
    header = pickle.dumps(result, protocol=5, buffer_callback=buffers.append)
    raw = [b.raw() for b in buffers]
    sizes = [len(b) for b in raw]
    if not raw or sum(sizes) > PAGE:
        return None, result
    offset = page * PAGE
    for data in raw:
        _destination[offset:offset+len(data)] = data
        offset += len(data)
    return sizes, header


class Pages:
    def __init__(self, context, count=PAGES):
        self.storage = context.RawArray("B", count*PAGE)
        self.free = deque(range(count))

    def receive(self, page, future):
        # The future keeps its page until ready(). Then the last CPU view,
        # including a sliced array retained after upload, owns its lifetime.
        try:
            sizes, header = future.result()
        except BaseException:
            self.free.append(page)
            raise
        if sizes is None:
            self.free.append(page)
            return header
        owner = (ctypes.c_ubyte * PAGE).from_buffer(self.storage, page * PAGE)
        weakref.finalize(owner, self.free.append, page)
        block = memoryview(owner).cast("B")
        parts = []
        offset = 0
        for size in sizes:
            parts.append(block[offset:offset+size])
            offset += size
        return pickle.loads(header, buffers=parts)
