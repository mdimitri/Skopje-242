"""Windows graphics preference for the game, verified against the live OpenGL context."""
import ctypes as ct
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
active = ""
targets = ()
device_ids = ()
preference = 0


def adapters():
    """DXGI's first hardware adapter for high performance and power saving."""
    ptr = ct.c_void_p
    def method(obj, slot, *args):
        table = ct.cast(obj, ct.POINTER(ct.POINTER(ptr))).contents
        return ct.WINFUNCTYPE(ct.c_long, ptr, *args)(table[slot])

    class Desc(ct.Structure):
        _fields_ = [("name", ct.c_wchar * 128), ("ids", ct.c_uint * 4),
                    ("memory", ct.c_size_t * 3), ("luid", ct.c_long * 2), ("flags", ct.c_uint)]

    factory, adapter = ptr(), ptr()
    factory_id = uuid.UUID("c1b6694f-ff09-44a9-b03c-77900a0a1d17").bytes_le  # IDXGIFactory6
    adapter_id = uuid.UUID("29038f61-3839-4626-91fd-086879011a05").bytes_le  # IDXGIAdapter1
    ct.oledll.dxgi.CreateDXGIFactory1(factory_id, ct.byref(factory))
    orders = []
    try:
        enum = method(factory, 29, ct.c_uint, ct.c_uint, ptr, ptr)
        for policy in (2, 1):
            devices = []
            index = 0
            while enum(factory, index, policy, adapter_id, ct.byref(adapter)) >= 0:
                desc = Desc()
                try:
                    if method(adapter, 10, ptr)(adapter, ct.byref(desc)) < 0:
                        raise OSError("DXGI GetDesc1 failed")
                finally:
                    method(adapter, 2)(adapter)
                if not desc.flags & 2:  # DXGI_ADAPTER_FLAG_SOFTWARE
                    devices.append((desc.name, bytes(desc.luid), desc.memory[0]))
                index += 1
            if not devices:
                raise OSError("DXGI found no hardware adapter")
            orders.append(devices)
    finally:
        method(factory, 2)(factory)
    fast, saving = (order[0] for order in orders)
    if fast == saving and len(orders[0]) > 1:
        # Windows can put the current app preference first in BOTH lists.
        # Recover the discrete/integrated pair by dedicated video memory.
        ranked = sorted(orders[0], key=lambda d: d[2], reverse=True)
        fast, saving = ranked[0], ranked[-1]
    return fast[:2], saving[:2]


def game_exe():
    """A venv forwards to a shared interpreter. Give Windows a game-only image path."""
    exe = Path(sys.executable)
    runtime = ROOT / ".runtime"
    folder = runtime / "graphics"
    if getattr(sys, "frozen", False) or exe.parent in (folder, runtime / "python"):
        return exe
    base = Path(sys.base_prefix)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "python.exe"
    # Store Python's extension modules cannot be loaded directly outside its package.
    for source in [base / "python.exe", *base.glob("*.dll"), *(base / "DLLs").glob("*.dll"),
                   *(base / "DLLs").glob("*.pyd")]:
        dest = target if source.suffix.lower() == ".exe" else folder / source.name
        if not dest.exists() or dest.stat().st_mtime_ns != source.stat().st_mtime_ns:
            shutil.copy2(source, dest)
    paths = [folder, base / "Lib", Path(sys.prefix) / "Lib/site-packages",
             ROOT / "src", ROOT / "tools", ROOT]
    pth = folder / f"python{sys.version_info.major}{sys.version_info.minor}._pth"
    content = "\n".join(map(str, paths)) + "\nimport site\n"
    if not pth.exists() or pth.read_text(encoding="utf-8") != content:
        pth.write_text(content, encoding="utf-8")
    return target


def set_preference(exe, value):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences") as key:
        try:
            old = winreg.QueryValueEx(key, str(exe))[0]
        except FileNotFoundError:
            old = ""
        other = [v for v in old.split(";") if v and not v.lower().startswith("gpupreference=")]
        new = ";".join([*other, f"GpuPreference={value}", ""])
        if new == old:
            return False
        winreg.SetValueEx(key, str(exe), 0, winreg.REG_SZ, new)
        return True


def fail(reason, exe):
    import settings
    policy = "Power saving" if preference else "High performance"
    expected = targets[preference] if targets else policy
    message = (f"Играта не може да ја потврди избраната графичка картичка.\n"
               f"Избрана — {expected}\nOpenGL — {active or 'непозната'}\n{reason}\n\n"
               "Windows → Settings → System → Display → Graphics\n"
               "Избери Add desktop app → Browse и додај ја оваа програма\n"
               f"{exe}\n\nOptions → {policy} ({expected}) → Save. Потоа пушти ја играта повторно.\n"
               "Со Ctrl+C копирај ја пораката заедно со патеката.\n"
               f"За стандардниот избор постави gpu_mode на 0 во {settings.PATH}.")
    logs = ROOT / "logs"
    try:
        logs.mkdir(exist_ok=True)
        (logs / "gpu-error.log").write_text(message, encoding="utf-8")
    except OSError:
        pass
    if sys.stderr is not None:
        print(message, file=sys.stderr)
    if "--test" not in sys.argv:
        if preference:
            message += "\n\nДа се врати најбрзата картичка за следното пуштање?"
        result = ct.windll.user32.MessageBoxW(None, message, "Скопје 242 · Графика", 0x14 if preference else 0x10)
        if preference and result == 6:
            cfg = settings.Settings()
            cfg["gpu_mode"] = 0
            cfg.save()
    raise SystemExit(1)


def prepare():
    global targets, device_ids, preference
    if os.name != "nt" or targets or any(a in sys.argv for a in ("--help", "-h", "--sound-dry")):
        return
    import settings
    preference = int(settings.Settings()["gpu_mode"] == 1)
    exe = Path(sys.executable)
    try:
        targets, device_ids = zip(*adapters())
        if device_ids[0] == device_ids[1]:
            preference = 0
            return
        exe = game_exe()
        changed = set_preference(exe, 1 if preference else 2)
        restarted = os.environ.pop("SK242_GPU_RESTART", None)
        if changed or exe != Path(sys.executable):
            if restarted:
                fail("Windows не ја задржа поставката за графика.", exe)
            args = sys.argv[1:] if getattr(sys, "frozen", False) else getattr(sys, "orig_argv", [None, *sys.argv])[1:]
            raise SystemExit(subprocess.call([str(exe), *args], env=dict(os.environ, SK242_GPU_RESTART="1")))
    except OSError as error:
        fail(str(error), exe)


def matches(expected, renderer):
    def clean(name):
        return re.sub(r"[^a-z0-9]", "", re.sub(r"\((r|tm)\)", "", name.lower()))
    return bool(expected) and clean(expected) == clean(renderer.split("/")[0])


def renderer_id(gl):
    """Match the Windows adapter LUID even when two cards have identical names."""
    get = gl.rlGetProcAddress(b"glGetUnsignedBytevEXT")
    integers = gl.rlGetProcAddress(b"glGetIntegerv")
    strings = gl.rlGetProcAddress(b"glGetStringi")
    if gl.ffi.NULL in (get, integers, strings):
        return None
    count = gl.ffi.new("int *")
    gl.ffi.cast("void(*)(unsigned, int *)", integers)(0x821D, count)
    extension = gl.ffi.cast("const char *(*)(unsigned, unsigned)", strings)
    if not any(gl.ffi.string(extension(0x1F03, i)) == b"GL_EXT_memory_object_win32" for i in range(count[0])):
        return None
    luid = gl.ffi.new("unsigned char[8]")
    gl.ffi.cast("void(*)(unsigned, unsigned char *)", get)(0x9599, luid)
    return bytes(gl.ffi.buffer(luid))


def verify():
    global active
    if os.name != "nt":
        return
    import raylib as gl
    active = ""
    address = gl.rlGetProcAddress(b"glGetString")
    if address != gl.ffi.NULL:
        name = gl.ffi.cast("const char *(*)(unsigned)", address)(0x1F01)  # GL_RENDERER
        if name != gl.ffi.NULL:
            active = gl.ffi.string(name).decode("utf-8", "replace")
    if not active or not targets:
        fail("", sys.executable)
    luid = renderer_id(gl)
    correct = luid == device_ids[preference] if luid is not None else matches(targets[preference], active)
    if not correct:
        fail("", sys.executable)
