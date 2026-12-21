"""One asynchronous ground readback and one CPU grass build in flight."""
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
import numpy as np
from .native import I, U, P, Z, gl, buffer, delete

PACK, READ = 0x88EB, 0x8CA8


class GrassStream:
    def __init__(self, size):
        self.size = size
        self.bind = gl("glBindBuffer", None, U, U)
        self.fb = gl("glBindFramebuffer", None, U, U)
        self.pbo = buffer(PACK, size*size*4, usage=0x88E1)
        self.worker = ThreadPoolExecutor(1, "grass-build")
        self.job = self.fence = None

    def request(self, key, entry, detail):
        self.key, self.entry, self.detail = key, entry, detail
        self.fb(READ, entry[0].id)
        self.bind(PACK, self.pbo)
        gl("glReadPixels", None, I,I,I,I,U,U,P)(0,0,self.size,self.size,0x1908,0x1401,None)
        self.bind(PACK, 0)
        self.fb(READ, 0)
        self.fence = gl("glFenceSync", P,U,U)(0x9117,0)

    def poll(self, st):
        import grass
        if self.fence:
            status = gl("glClientWaitSync", U,P,U,c.c_uint64)(self.fence,1,0)
            if status == 0x911B:
                return False
            gl("glDeleteSync", None,P)(self.fence)
            self.fence = None
            if status == 0x911D:
                raise RuntimeError("grass readback fence failed")
            pixels = np.empty((self.size,self.size,4),np.uint8)
            self.bind(PACK,self.pbo)
            gl("glGetBufferSubData",None,U,Z,Z,P)(PACK,0,pixels.nbytes,pixels.ctypes.data)
            self.bind(PACK,0)
            self.job = self.worker.submit(grass.grass_arrays,st.world,self.key,pixels[::-1,:,:3],self.detail)
        if self.job:
            if not self.job.done():
                return False
            job, self.job = self.job, None
            arrays = job.result()
            if st.ground.get(self.key) is self.entry and st.detail == self.detail and arrays is not None:
                st.grass[self.key] = grass.flower_model(arrays)
        return True

    def close(self):
        self.worker.shutdown(cancel_futures=True)
        if self.fence:
            gl("glDeleteSync", None,P)(self.fence)
        delete(self.pbo)
