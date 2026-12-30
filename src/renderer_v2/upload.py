"""Staged, render-thread uploads. Unfinished models stay private until publication."""
import ctypes
from functools import lru_cache
import os
import sys
import time

import numpy as np

import gl3d
from frame_native import kernels
from .native import U, P, Z, gl

ARRAY = 0x8892
BLOCK = 512 * 1024
NATIVE_UPLOAD = (sys.platform == "win32" and hasattr(kernels, "StreamUpload")
                 and os.getenv("SK242_NATIVE_UPLOAD") == "1")


@lru_cache(None)
def _entry_points():
    return tuple(ctypes.cast(fn, P).value for fn in (
        gl("glBindBuffer", None, U, U),
        gl("glBufferData", None, U, Z, P, U),
        gl("glBufferSubData", None, U, Z, Z, P)))


class Upload:
    def __init__(self, arrays):
        # Let raylib create its normal VAO and material. Replace the three
        # attribute stores without changing their handles or the VAO layout.
        arrays = tuple(np.ascontiguousarray(a, dtype=dtype) for a, dtype in
                       zip(arrays, (np.float32, np.float32, np.uint8), strict=True))
        self.count = len(arrays[0])
        if self.count < 3 or self.count % 3 or any(
                a.shape != (self.count, width) for a, width in zip(arrays, (3, 2, 4))):
            raise ValueError("invalid triangle streams")
        self.model = gl3d.make_model(*(a[:3] for a in arrays))
        mesh = self.model.meshes[0]
        self.streams = [(mesh.vboId[i], a) for i, a in zip((0, 1, 3), arrays)]
        self.offset = 0
        self.transfer = None
        if NATIVE_UPLOAD:
            self.transfer = kernels.StreamUpload(self.streams, BLOCK, *_entry_points())

    def advance(self, deadline):
        if self.transfer is not None:
            if not self.transfer.advance(float("inf") if deadline is None else deadline):
                return None
            self.transfer = None
            self.streams.clear()
        elif not self._advance_python(deadline):
            return None
        mesh = self.model.meshes[0]
        mesh.vertexCount = self.count
        mesh.triangleCount = self.count // 3
        model, self.model = self.model, None
        return model

    def _advance_python(self, deadline):
        bind = gl("glBindBuffer", None, U, U)
        allocate = gl("glBufferData", None, U, Z, P, U)
        write = gl("glBufferSubData", None, U, Z, Z, P)
        try:
            while self.streams:
                handle, data = self.streams[-1]
                bind(ARRAY, handle)
                if data.nbytes <= BLOCK:
                    allocate(ARRAY, data.nbytes, data.ctypes.data, 0x88E4)
                    self.streams.pop()
                    if self.streams and deadline is not None and time.perf_counter() >= deadline:
                        return None
                    continue
                if self.offset == 0:
                    allocate(ARRAY, data.nbytes, None, 0x88E4)
                size = min(BLOCK, data.nbytes - self.offset)
                write(ARRAY, self.offset, size, data.ctypes.data + self.offset)
                self.offset += size
                if self.offset == data.nbytes:
                    self.streams.pop()
                    self.offset = 0
                if self.streams and deadline is not None and time.perf_counter() >= deadline:
                    return None
        finally:
            bind(ARRAY, 0)
        return True

    def cancel(self):
        gl3d.free_model(self.model)
        self.model = None
        self.transfer = None
        self.streams.clear()
