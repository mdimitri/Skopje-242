"""Optional compiled frame loops. The Python paths remain available for other ABIs and comparison."""
import os

kernels = None
if os.environ.get("SK242_NATIVE", "1") != "0":
    try:
        import _frame as kernels
    except ImportError:
        pass


# Bind the renderer only in processes that actually load raylib.
driver = None


def bind_graphics(rl):
    global driver
    if kernels and driver is None and hasattr(kernels, "Draw"):
        ffi = rl.ffi
        if [ffi.sizeof(t) for t in ("Mesh","Material","Shader","Matrix")] == [120,40,16,64]:
            driver = kernels.Draw(rl)
    return driver
