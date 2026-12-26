"""Where the game's work runs on a hybrid CPU (Intel P-cores + E-cores) under Windows.

The window thread has higher priority than loading work. Background worker processes use below-normal priority and EcoQoS.
Elsewhere (Linux, macOS, an old Windows) every call is a silent no-op."""
import sys

_PROCESS_POWER_THROTTLING = 4                  # ProcessPowerThrottling (PROCESS_INFORMATION_CLASS)
_EXECUTION_SPEED = 0x1                         # PROCESS_POWER_THROTTLING_EXECUTION_SPEED
ABOVE_NORMAL, BELOW_NORMAL = 0x8000, 0x4000    # priority classes
_CPU_SETS = None
_LOADING_CPUS = ()


def _hybrid_cpu_sets():
    """Return (p_core_ids, e_core_ids) on Windows hybrid CPUs (Intel 12th+ Gen), else ((), ())."""
    global _CPU_SETS, _LOADING_CPUS
    if _CPU_SETS is not None:
        return _CPU_SETS
    if sys.platform != "win32":
        _CPU_SETS = ((), ())
        return _CPU_SETS
    try:
        import ctypes
        from ctypes import wintypes

        class _CPU_SET_INFO(ctypes.Structure):
            _fields_ = [
                ("Size", wintypes.DWORD), ("Type", wintypes.DWORD), ("Id", wintypes.DWORD),
                ("Group", wintypes.WORD), ("LogicalProcessorIndex", ctypes.c_ubyte),
                ("CoreIndex", ctypes.c_ubyte), ("LastLevelCacheIndex", ctypes.c_ubyte),
                ("NumaNodeIndex", ctypes.c_ubyte), ("EfficiencyClass", ctypes.c_ubyte),
                ("AllFlags", ctypes.c_ubyte), ("Reserved", wintypes.DWORD),
                ("AllocationTag", ctypes.c_uint64),
            ]

        k32 = ctypes.windll.kernel32
        need = wintypes.DWORD(0)
        k32.GetSystemCpuSetInformation(None, 0, ctypes.byref(need), 0, 0)
        if need.value <= 0:
            _CPU_SETS = ((), ())
            return _CPU_SETS
        buf = (ctypes.c_ubyte * need.value)()
        if not k32.GetSystemCpuSetInformation(buf, need.value, ctypes.byref(need), 0, 0):
            _CPU_SETS = ((), ())
            return _CPU_SETS
        rows = []
        cores = {}
        off = 0
        while off < need.value:
            info = _CPU_SET_INFO.from_buffer(buf, off)
            rows.append((int(info.EfficiencyClass), int(info.Id)))
            if info.Group == 0:
                cores.setdefault((info.EfficiencyClass, info.CoreIndex), []).append(info.LogicalProcessorIndex)
            off += info.Size
        effs = {e for e, _ in rows}
        if len(effs) >= 2:
            hi = max(effs)
            p_ids = tuple(cid for e, cid in rows if e == hi)
            e_ids = tuple(cid for e, cid in rows if e < hi)
            _CPU_SETS = (p_ids, e_ids)
            # One worker per physical P-core first, then its siblings, then E-cores.
            order = sorted((-eff, sibling, cpu) for (eff, _), group in cores.items()
                           for sibling, cpu in enumerate(group))
            _LOADING_CPUS = tuple(cpu for _, _, cpu in order)
        else:
            _CPU_SETS = ((), ())
    except Exception:  # noqa: BLE001
        _CPU_SETS = ((), ())
    return _CPU_SETS


def thread_priority(priority):
    """Adjust only the calling thread. Windows priorities 2 and -1 are highest and below normal."""
    import os
    if sys.platform != "win32" or os.environ.get("SK242_NOSCHED"):
        return False
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentThread.restype = wintypes.HANDLE
        kernel.SetThreadPriority.argtypes = (wintypes.HANDLE, ctypes.c_int)
        return bool(kernel.SetThreadPriority(kernel.GetCurrentThread(), priority))
    except (AttributeError, OSError):
        return False


def _apply(prio, eco):
    import os
    if sys.platform != "win32" or os.environ.get("SK242_NOSCHED"):
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class _PPT(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]
        k = ctypes.windll.kernel32
        h = k.GetCurrentProcess()
        k.SetPriorityClass(h, prio)
        st = _PPT(1, _EXECUTION_SPEED, _EXECUTION_SPEED if eco else 0)
        k.SetProcessInformation(h, _PROCESS_POWER_THROTTLING, ctypes.byref(st), ctypes.sizeof(st))
        return True
    except Exception:  # noqa: BLE001 - not available: leave the defaults
        return False


def worker():
    """A background worker process: efficiency cores, low priority."""
    ok = _apply(BELOW_NORMAL, True)
    import os
    if sys.platform == "win32" and not os.environ.get("SK242_NOSCHED"):
        _, e_ids = _hybrid_cpu_sets()
        if e_ids:
            try:
                import ctypes
                from ctypes import wintypes
                k = ctypes.WinDLL("kernel32", use_last_error=True)
                k.GetCurrentProcess.restype = wintypes.HANDLE
                k.SetProcessDefaultCpuSets.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG)
                arr = (wintypes.ULONG * len(e_ids))(*e_ids)
                k.SetProcessDefaultCpuSets(k.GetCurrentProcess(), arr, len(e_ids))
            except Exception:  # noqa: BLE001
                pass
    return ok


def game(loading_slot=None):
    """Disable EcoQoS. Prefer P-cores for the window and spread short-lived baking workers across the allowed cores."""
    import os
    if sys.platform != "win32" or os.environ.get("SK242_NOSCHED"):
        return ""
    note = []
    try:
        import ctypes
        from ctypes import wintypes

        class _PPT(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = k.GetCurrentThread.restype = wintypes.HANDLE      # (a plain int restype cut the handle: the calls failed)
        k.SetProcessInformation.argtypes = k.SetThreadInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        k.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        if loading_slot is None:
            k.SetPriorityClass(k.GetCurrentProcess(), ABOVE_NORMAL)
        st = _PPT(1, _EXECUTION_SPEED, 0)          # execution speed + ignore timer resolution: both forced OFF (high QoS)
        ok = k.SetProcessInformation(k.GetCurrentProcess(), _PROCESS_POWER_THROTTLING, ctypes.byref(st), ctypes.sizeof(st))
        tt = _PPT(1, _EXECUTION_SPEED, 0)
        ok2 = k.SetThreadInformation(k.GetCurrentThread(), 3, ctypes.byref(tt), ctypes.sizeof(tt))   # ThreadPowerThrottling
        note.append(f"throttling off: process {'ok' if ok else 'failed %d' % ctypes.get_last_error()}, frame thread {'ok' if ok2 else 'failed %d' % ctypes.get_last_error()}")
        p_ids, e_ids = _hybrid_cpu_sets()
        if loading_slot is not None:
            if _LOADING_CPUS:
                k.GetProcessAffinityMask.argtypes = (wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p)
                k.SetProcessAffinityMask.argtypes = (wintypes.HANDLE, ctypes.c_size_t)
                allowed, system = ctypes.c_size_t(), ctypes.c_size_t()
                if k.GetProcessAffinityMask(k.GetCurrentProcess(), ctypes.byref(allowed), ctypes.byref(system)):
                    order = [cpu for cpu in _LOADING_CPUS if allowed.value & (1 << cpu)]
                    if loading_slot < len(order):
                        k.SetProcessAffinityMask(k.GetCurrentProcess(), ctypes.c_size_t(1 << order[loading_slot]))
            return ""
        if p_ids and e_ids:
            try:
                k.SetThreadSelectedCpuSets.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG)
                arr = (wintypes.ULONG * len(p_ids))(*p_ids)
                if k.SetThreadSelectedCpuSets(k.GetCurrentThread(), arr, len(p_ids)):
                    note.append(f"P-cores preferred ({len(p_ids)}P/{len(e_ids)}E)")
            except Exception:  # noqa: BLE001
                pass

        class _SPS(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte), ("BatteryLifePercent", ctypes.c_ubyte),
                        ("SystemStatusFlag", ctypes.c_ubyte), ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]
        ps = _SPS()
        if k.GetSystemPowerStatus(ctypes.byref(ps)):
            note.append({0: "on battery", 1: "on AC power"}.get(ps.ACLineStatus, "power unknown")
                        + (", battery saver ON" if ps.SystemStatusFlag else ""))
    except Exception as e:  # noqa: BLE001
        note.append(f"throttling not changed ({e})")
    return "; ".join(note)


def cpu_now():
    """Logical CPU the calling thread runs on right now (Windows), or -1."""
    if sys.platform != "win32":
        return -1
    try:
        import ctypes
        return int(ctypes.windll.kernel32.GetCurrentProcessorNumber())
    except Exception:  # noqa: BLE001
        return -1
