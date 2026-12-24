"""Amit Macen és Linuxon a `ps` és a jelek adnak, Windowson a rendszertől kérdezve. Máshol nem töltődik be semmi belőle.

A Claude Code Windowson a folyamat indulását a rendszer saját számlálójával jegyzi fel (100 ns, 1601-től),
ezért az egyezés pontos: egy újra kiosztott pid nem látszik a régi munkamenetnek.
"""
from __future__ import annotations
import ctypes
import subprocess
import time

_QUERY = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION: a más felhasználóéra nem ad választ, és az rendben van
_EPOCH = 116444736000000000


def _api():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype, k.OpenProcess.argtypes = ctypes.c_void_p, (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
    k.GetProcessTimes.argtypes = (ctypes.c_void_p, *[ctypes.POINTER(ctypes.c_uint64)] * 4)
    k.K32EnumProcesses.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32))
    k.CloseHandle.argtypes = (ctypes.c_void_p,)
    return k


def _started(k, pid: int) -> int | None:
    """A futó folyamat indulása; None, ha nincs ilyen, már kilépett, vagy nem a miénk."""
    handle = k.OpenProcess(_QUERY, 0, pid)
    if not handle:
        return None
    try:
        made, ended, kernel, user = (ctypes.c_uint64() for _ in range(4))
        ok = k.GetProcessTimes(handle, *map(ctypes.byref, (made, ended, kernel, user)))
        return made.value if ok and made.value and not ended.value else None
    finally:
        k.CloseHandle(handle)


def same(pid: int, start: str) -> bool:
    return 0 < pid < 2 ** 32 and str(_started(_api(), pid)) == start


def clock(ticks: int) -> str:
    """Ugyanaz az alak, amelyet a `ps` ír UTC-ben."""
    return time.asctime(time.gmtime((ticks - _EPOCH) // 10 ** 7))


def processes() -> dict[int, str]:
    k, room = _api(), 4096
    while True:
        ids, used = (ctypes.c_uint32 * room)(), ctypes.c_uint32()
        if not k.K32EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(used)):
            return {}
        if used.value < ctypes.sizeof(ids):
            break
        room *= 2  # tele lett: lehet, hogy nem fért ki mind
    found = ((pid, _started(k, pid)) for pid in ids[:used.value // 4] if pid)
    return {pid: " ".join(clock(at).split()) for pid, at in found if at}


class _Memory(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32), *[(n, ctypes.c_uint64) for n in ("total", "free", "a", "b", "c", "d", "e")]]


def memory() -> int:
    m = _Memory(size=ctypes.sizeof(_Memory))
    ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(m))
    return m.total


def stop(pid: int) -> None:
    """A folyamat és minden gyereke: a `.cmd` indító leállítása a mögötte futó programot életben hagyná."""
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=10)
