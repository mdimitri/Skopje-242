"""Faster pyray: imported once at start-up, before anything draws.

pyray wraps every raylib function in a Python function that walks all arguments (string encoding, pointer conversion)
and builds structs through a generic constructor with a weak-reference table. For the many functions whose C
arguments are all plain values (numbers, structs by value) that work does nothing, so the pyray name is pointed at the
raw cffi function instead; it takes the same arguments (cdata structs, or tuples for structs) and returns the same.
(Structs passed by value are copied as they are by both, pointer fields included.)
Functions with any pointer or string argument, or a string result, keep the pyray wrapper.
Plain float/int structs (Vector2/3/4, Color, Rectangle, Matrix ...) get a lean constructor (no weak-reference entry:
they hold no pointers that would need keeping alive)."""
import os

import pyray
import raylib

ffi = raylib.ffi
lib = raylib.rl
_new = ffi.new
patched = 0


def _plain(t):
    """True when a C type holds no pointers (numbers and nested plain structs only)."""
    if t.kind == "primitive" or t.kind == "enum":
        return True
    if t.kind == "struct":
        return all(_plain(f[1].type) for f in (t.fields or ()))
    if t.kind == "array":
        return _plain(t.item)
    return False


def _install():
    global patched
    for name in dir(lib):
        f = getattr(lib, name)
        try:
            ft = ffi.typeof(f)
        except TypeError:
            continue
        if ft.kind != "function" or ft.ellipsis:
            continue
        if any(a.kind == "pointer" for a in ft.args):
            continue                                     # pointers / strings: pyray converts these
        if ft.result.kind == "pointer":
            continue
        u = pyray._underscore(name) if hasattr(pyray, "_underscore") else None
        if u and hasattr(pyray, u):
            setattr(pyray, u, f)
            patched += 1
    for st in ("Vector2", "Vector3", "Vector4", "Color", "Rectangle", "Matrix", "Quaternion"):
        try:
            t = ffi.typeof(st)
        except Exception:  # noqa: BLE001
            continue
        if not _plain(t):
            continue
        n = len(t.fields)
        decl = st + " *"

        def make(*a, _d=decl, _n=n):
            return _new(_d, a if len(a) == _n else a + (0,) * (_n - len(a)))[0]
        setattr(pyray, st, make)


def _uniform_setter(wrapped, raw):
    """Shader uniforms: hundreds of calls a frame, all handing over a ready C array, which the raw function takes as it is."""
    def setter(*a):
        try:
            return raw(*a)
        except TypeError:                                    # a struct by value or a Python list: the wrapper converts it
            return wrapped(*a)
    return setter


if os.environ.get("SK242_FASTRL", "1") != "0":
    _install()
    from frame_native import bind_graphics
    _driver = bind_graphics(raylib)
    if _driver and hasattr(_driver, "vertex3f"):
        for _name, _fn in (("rlVertex3f", _driver.vertex3f), ("rlVertex2f", _driver.vertex2f),
                           ("rlColor4ub", _driver.color4ub), ("rlTexCoord2f", _driver.tex_coord)):
            setattr(raylib, _name, _fn)
            setattr(pyray, pyray._underscore(_name), _fn)

    from frame_native import kernels
    if os.name == "nt" and _driver and hasattr(kernels, "FrameCalls") and os.environ.get("SK242_FRAME_CALLS", "1") != "0":
        for _name, _fn in kernels.FrameCalls().bind(raylib).items():
            setattr(raylib, _name, _fn)
            _alias = pyray._underscore(_name)
            if getattr(pyray, _alias, None) is getattr(lib, _name):
                setattr(pyray, _alias, _fn)
    pyray.set_shader_value = _uniform_setter(pyray.set_shader_value, raylib.SetShaderValue)
    pyray.set_shader_value_v = _uniform_setter(pyray.set_shader_value_v, raylib.SetShaderValueV)


# ---------------------------------------------------------------------------- the loading screen: draw calls that keep the interpreter
# Every cffi call gives the interpreter lock away.  While a loading thread computes, getting it back costs a thread switch or
# more, and a frame of the loading screen makes ~500 calls: a 1 ms frame took 40 ms.  hold(True) points the small drawing and
# input functions at the same C functions called with the lock kept, so a frame is one piece; EndDrawing still lets go.
_HELD = ("Draw", "Is", "GetScreen", "GetMouse", "GetKey", "GetFrame", "GetRender", "BeginScissor", "EndScissor", "MeasureText", "CheckCollisionPoint")
_held = None                       # [(module, name, normal function, lock-keeping function)]


def _ctype(t, made={}):            # noqa: B006 - the cache
    import ctypes as C
    if t.kind == "pointer":
        return C.c_void_p
    if t.kind == "primitive":
        size = ffi.sizeof(t)
        if t.cname in ("float", "double"):
            return C.c_float if size == 4 else C.c_double
        if t.cname in ("_Bool", "bool"):
            return C.c_bool
        return getattr(C, ("c_uint" if int(ffi.cast(t, -1)) > 0 else "c_int") + str(size * 8))
    if t.kind == "enum":
        return C.c_int
    if t.kind == "struct":
        if t.cname not in made:
            made[t.cname] = type(t.cname.split()[-1], (C.Structure,), {"_fields_": [(n, _ctype(f.type)) for n, f in t.fields]})
        return made[t.cname]
    raise TypeError(t.cname)


def _keeping(name):
    """The C function `name`, called without giving the interpreter lock away; None when its types are not simple enough."""
    import ctypes as C
    f = getattr(lib, name)
    ft = ffi.typeof(f)
    res = ft.result
    if ft.ellipsis or res.kind not in ("void", "primitive", "struct"):
        return None
    if any(a.kind == "pointer" and a.item.cname != "char" for a in ft.args):
        return None
    try:
        ret = None if res.kind == "void" else _ctype(res)
        call = C.PYFUNCTYPE(ret, *(C.c_char_p if a.kind == "pointer" else _ctype(a) for a in ft.args))(
            int(ffi.cast("uintptr_t", ffi.addressof(lib, name))))
    except TypeError:
        return None
    conv = [(i, _ctype(a)) for i, a in enumerate(ft.args) if a.kind == "struct"]
    whole = [i for i, a in enumerate(ft.args) if a.kind == "primitive" and a.cname not in ("float", "double")]
    buf, out = ffi.buffer, res.cname + " *"

    def held(*a):
        a = list(a)
        for i, S in conv:
            v = a[i]
            a[i] = S(*v) if type(v) is tuple else S.from_buffer_copy(buf(v if ffi.typeof(v).kind == "pointer" else ffi.addressof(v)))
        for i in whole:
            a[i] = int(a[i])
        r = call(*a)
        return _new(out, ffi.from_buffer(out, r)[0])[0] if res.kind == "struct" else r
    return held


def hold(on):
    """Loading: True.  In the game no Python thread competes for long, and the normal calls are cheaper."""
    global _held
    if os.environ.get("SK242_FASTRL", "1") == "0" or os.environ.get("SK242_HOLD") == "0":
        return
    if _held is None:
        _held = []
        for name in dir(lib):
            if not name.startswith(_HELD) or name.startswith(("DrawModel", "DrawMesh", "DrawBillboard", "IsAudio", "IsSound", "IsMusic", "IsWave")):
                continue
            u = pyray._underscore(name) if hasattr(pyray, "_underscore") else None
            try:
                new = _keeping(name)
            except TypeError:
                continue
            if new is None:
                continue
            if u and getattr(pyray, u, None) is getattr(lib, name):
                _held.append((pyray, u, getattr(pyray, u), new))
            if hasattr(raylib, name):
                _held.append((raylib, name, getattr(raylib, name), new))
    for mod, name, normal, new in _held:
        setattr(mod, name, new if on else normal)
