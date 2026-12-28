"""Staged, render-thread uploads. Unfinished models stay private until publication."""
import time

import gl3d
from .native import U, P, Z, gl

ARRAY = 0x8892
BLOCK = 512 * 1024


class Upload:
    def __init__(self, arrays):
        # Let raylib create its normal VAO and material. Replace the three
        # attribute stores without changing their handles or the VAO layout.
        self.model = gl3d.make_model(*(a[:3] for a in arrays))
        mesh = self.model.meshes[0]
        self.count = len(arrays[0])
        self.streams = [(mesh.vboId[i], a) for i, a in zip((0, 1, 3), arrays)]
        self.offset = 0

    def advance(self, deadline):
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
        mesh = self.model.meshes[0]
        mesh.vertexCount = self.count
        mesh.triangleCount = self.count // 3
        model, self.model = self.model, None
        return model

    def cancel(self):
        gl3d.free_model(self.model)
        self.model = None
        self.streams.clear()
