"""What the check scripts need on Windows: a browser stand-in, Ctrl+C, a double-click, and files that behave as in a OneDrive folder."""
import contextlib
import ctypes
import getpass
import shutil
import subprocess
import sys
import time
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


def in_bin(origin: Path) -> dict[Path, tuple[Path, Path]]:
    """What is in this user's recycle bin from below `origin`: by its old path, the file and the note about it."""
    user = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], check=True, capture_output=True, text=True, encoding="oem").stdout.strip().split(",")[1].strip('"')
    found = {}
    for note in (Path(origin.anchor) / "$Recycle.Bin" / user).glob("$I*"):
        data = note.read_bytes()
        # The version, the size, when it was deleted, and since Windows 10 the length of the path.
        path = data[28:] if data[0] == 2 else data[24:]
        old = Path(path.decode("utf-16-le").split("\0")[0])
        if old.is_relative_to(origin):
            found[old] = (note.with_name("$R" + note.name[2:]), note)
    return found


def speaks_german() -> bool:
    """Whether Windows shows its own texts in German."""
    return ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 7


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


def is_out_of_sight() -> bool:
    """Whether nobody can see the windows that this script opens, as in a job run by a service."""
    flags, size = (wintypes.DWORD * 3)(), wintypes.DWORD()
    user = ctypes.WinDLL("user32")
    user.GetProcessWindowStation.restype = wintypes.HANDLE
    user.GetUserObjectInformationW(wintypes.HANDLE(user.GetProcessWindowStation()), 1, flags, ctypes.sizeof(flags), ctypes.byref(size))
    return not flags[2] & 1


def _inside(process: subprocess.Popen, code: str) -> str:
    """Runs `code` in the console of `process`, with `k` for kernel32 and `u` for user32."""
    start = (f"import ctypes, sys; from ctypes import wintypes; k, u = ctypes.WinDLL('kernel32'), ctypes.WinDLL('user32'); k.FreeConsole(); "
             f"k.AttachConsole({process.pid}) or sys.exit(1); k.CreateFileW.restype = k.GetConsoleWindow.restype = wintypes.HANDLE\n")
    return subprocess.run([sys.executable, "-X", "utf8", "-c", start + code], check=True, capture_output=True, encoding="utf-8").stdout


def wait_for_text(process: subprocess.Popen, wanted: str) -> None:
    """Waits until the last lines in the window of `process` contain `wanted`, however the window breaks them."""
    code = ("out = wintypes.HANDLE(k.CreateFileW('CONOUT$', 0xC0000000, 3, None, 3, 0, None)); text = ctypes.create_unicode_buffer(120 * 200)\n"
            "k.ReadConsoleOutputCharacterW(out, text, 120 * 200, wintypes.DWORD(0), ctypes.byref(wintypes.DWORD())); print(' '.join(text.value.split()))")
    end = time.monotonic() + 20
    while wanted.replace(" ", "") not in (shown := _inside(process, code).replace(" ", ""))[-500:]:
        assert time.monotonic() < end, f"the window never said {wanted!r}: {shown}"
        time.sleep(0.2)


def press_enter(process: subprocess.Popen) -> None:
    _inside(process, "u.PostMessageW(wintypes.HANDLE(k.GetConsoleWindow()), 0x102, 13, 0)")


def close_window(process: subprocess.Popen) -> None:
    """Presses the X of the window of `process`."""
    _inside(process, "window = wintypes.HANDLE(k.GetConsoleWindow()); k.FreeConsole(); u.PostMessageW(window, 0x10, 0, 0)")


def choose_folder(process: subprocess.Popen, folder: Path | None) -> None:
    """Answers Windows' own dialog for choosing a folder, which `process` shows. None cancels it."""
    user = ctypes.WinDLL("user32")
    visit = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def find(parent: int | None, kind: str, number: int) -> int | None:
        found, owner, name = [], wintypes.DWORD(), ctypes.create_unicode_buffer(64)

        def look(window: int, _: int) -> bool:
            user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
            user.GetClassNameW(wintypes.HWND(window), name, 64)
            if (owner.value, name.value, user.GetDlgCtrlID(wintypes.HWND(window))) == (process.pid, kind, number):
                found.append(window)
            return True

        user.EnumChildWindows(wintypes.HWND(parent), visit(look), 0)
        return found[0] if found else None

    end = time.monotonic() + 20
    while not ((dialog := find(None, "#32770", 0)) and (name := find(dialog, "Edit", 1152))):
        assert time.monotonic() < end and process.poll() is None, "no dialog"
        time.sleep(0.05)
    # It takes no answer before it has shown its first folder.
    time.sleep(1)
    if folder is not None:
        user.SendMessageW(wintypes.HWND(name), 0xC, 0, ctypes.c_wchar_p(str(folder)))
    user.PostMessageW(wintypes.HWND(find(dialog, "Button", 2 if folder is None else 1)), 0xF5, 0, 0)
