"""What the check scripts need on Windows: a browser stand-in, Ctrl+C, and files that behave as in a OneDrive folder."""
import contextlib
import ctypes
import getpass
import shutil
import subprocess
import sys
from collections.abc import Iterator
from ctypes import wintypes
from pathlib import Path

READ_ONLY, HIDDEN, NORMAL = 0x1, 0x2, 0x80
OFFLINE, ONLY_ONLINE = 0x1000, 0x441000


class Registration(ctypes.Structure):
    _fields_ = [("size", wintypes.ULONG), ("name", wintypes.LPCWSTR), ("version", wintypes.LPCWSTR), ("root", ctypes.c_void_p), ("root_length", wintypes.DWORD),
                ("file", ctypes.c_void_p), ("file_length", wintypes.DWORD), ("provider", ctypes.c_byte * 16)]


class Policies(ctypes.Structure):
    _fields_ = [("size", wintypes.ULONG), ("hydration", wintypes.USHORT * 2), ("population", wintypes.USHORT * 2), ("in_sync", wintypes.DWORD),
                ("hard_link", wintypes.DWORD), ("management", wintypes.DWORD)]


class Placeholder(ctypes.Structure):
    _fields_ = [("name", wintypes.LPCWSTR), ("times", ctypes.c_int64 * 4), ("attributes", wintypes.DWORD), ("size", ctypes.c_int64), ("identity", ctypes.c_char_p),
                ("identity_length", wintypes.DWORD), ("flags", wintypes.DWORD), ("result", ctypes.c_long), ("usn", ctypes.c_int64)]


def attributes(path: Path) -> int:
    return ctypes.windll.kernel32.GetFileAttributesW(str(path)) & 0xFFFFFFFF


def mark(path: Path, attribute: int) -> None:
    if not ctypes.windll.kernel32.SetFileAttributesW(str(path), attribute):
        raise ctypes.WinError()


@contextlib.contextmanager
def nothing_added(folder: Path) -> Iterator[None]:
    """Takes this user's right to add files and folders to `folder` itself."""
    subprocess.run(["icacls", str(folder), "/deny", f"{getpass.getuser()}:(WD,AD)"], check=True, capture_output=True)
    try:
        yield
    finally:
        subprocess.run(["icacls", str(folder), "/remove:d", getpass.getuser()], check=True, capture_output=True)


@contextlib.contextmanager
def held(path: Path, access: int = 0x1, share: int = 0) -> Iterator[wintypes.HANDLE]:
    """Opens a file or folder, by default so that no other program can."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    handle = kernel.CreateFileW(str(path), access, share, None, 3, 0x02000000, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield wintypes.HANDLE(handle)
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def cloud():
    library = ctypes.OleDLL("cldapi")
    library.CfConvertToPlaceholder.argtypes = [wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    return library


def start_sync(folder: Path) -> None:
    """Makes `folder` a sync folder like OneDrive's, with a service that never answers."""
    registration = Registration(ctypes.sizeof(Registration), "Spleen test", "1", None, 0, None, 0, (ctypes.c_byte * 16)(*b"spleen test only"))
    everything_there = (wintypes.USHORT * 2)(3, 0)
    policies = Policies(ctypes.sizeof(Policies), (wintypes.USHORT * 2)(2, 0), everything_there, 0, 0, 0)
    cloud().CfRegisterSyncRoot(str(folder), ctypes.byref(registration), ctypes.byref(policies), 0)


def stop_sync(folder: Path) -> None:
    cloud().CfUnregisterSyncRoot(str(folder))


def leave_online(path: Path, size: int) -> None:
    """Creates `path` as a file whose contents only the service has."""
    placeholder = Placeholder(path.name, (ctypes.c_int64 * 4)(*[133_000_000_000_000_000] * 4), NORMAL, size, b"x", 1, 2, 0, 0)
    cloud().CfCreatePlaceholders(str(path.parent), ctypes.byref(placeholder), 1, 0, None)
    assert attributes(path) & ONLY_ONLINE


def sync(path: Path) -> None:
    """Makes the ordinary file at `path` one that the service knows and keeps on this PC."""
    with held(path, 0x100, 7) as handle:
        cloud().CfConvertToPlaceholder(handle, b"x", 1, 1, None, None)


def fake_browser(folder: Path, out: Path) -> None:
    """Puts a rundll32.exe in `folder` that writes the link it should open to `out`. It is this Python, which takes
    rundll32's first argument for the name of a script in the current folder."""
    folder.mkdir()
    shutil.copy(sys.executable, folder / "rundll32.exe")
    shutil.copy(Path(sys.prefix) / "pyvenv.cfg", folder)
    (folder / "url.dll,FileProtocolHandler").write_text(f"import os, sys\nopen({str(out) + '.part'!r}, 'w').write(sys.argv[1])\nos.replace({str(out) + '.part'!r}, {str(out)!r})\n")


def press_ctrl_c(process: subprocess.Popen) -> None:
    """Presses Ctrl+C in the console of `process`, which has to be one of its own."""
    code = (f"import ctypes, sys; k = ctypes.windll.kernel32; k.FreeConsole(); "
            f"sys.exit(not (k.AttachConsole({process.pid}) and k.SetConsoleCtrlHandler(None, True) and k.GenerateConsoleCtrlEvent(0, 0)))")
    subprocess.run([sys.executable, "-c", code], check=True)
