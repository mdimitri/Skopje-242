"""Optional GL entry points on the active Windows raylib context."""
import ctypes as c
from functools import lru_cache

U, I, P, Z = c.c_uint, c.c_int, c.c_void_p, c.c_ssize_t


@lru_cache(None)
def gl(name, result=None, *args):
    if not hasattr(c, "windll"):
        raise RuntimeError("WGL unavailable")
    lib = c.windll.opengl32
    lookup = lib.wglGetProcAddress
    lookup.restype = P
    address = lookup(name.encode())
    if address in (None, 1, 2, 3, P(-1).value):
        if not hasattr(lib, name):
            raise RuntimeError(name + " unavailable")
        address = c.cast(getattr(lib, name), P).value
    return c.WINFUNCTYPE(result, *args)(address)


def buffer(target, size, data=None, usage=0x88E0):
    handle = U()
    gl("glGenBuffers", None, I, P)(1, c.byref(handle))
    gl("glBindBuffer", None, U, U)(target, handle)
    gl("glBufferData", None, U, Z, P, U)(target, size, data, usage)
    gl("glBindBuffer", None, U, U)(target, 0)
    return handle.value


def delete(*handles):
    gl("glDeleteBuffers", None, I, P)(len(handles), (U*len(handles))(*handles))


def orphan_mesh_vbo(mesh, index, data, nbytes):
    """Upload dynamic vertex data with buffer orphaning so the GL driver never stalls on an in-flight draw."""
    try:
        vbo = int(mesh.vboId[index])
        if vbo:
            bind = gl("glBindBuffer", None, U, U)
            bufdata = gl("glBufferData", None, U, Z, P, U)
            bufsub = gl("glBufferSubData", None, U, Z, Z, P)
            ptr = data.ctypes.data if hasattr(data, "ctypes") else int(data)
            bind(0x8892, vbo)
            bufdata(0x8892, nbytes, None, 0x88E0)
            bufsub(0x8892, 0, nbytes, ptr)
            bind(0x8892, 0)
            return True
    except Exception:
        pass
    return False
