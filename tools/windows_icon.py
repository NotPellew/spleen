"""Give a built spleen.exe its icon, docs/icon.ico. Usage, on Windows: python tools/windows_icon.py spleen.exe

Blood can't add one, and what it does put into the program, such as the version and the wish for long paths, stays.
"""
import ctypes
import struct
import sys
from ctypes import wintypes
from pathlib import Path

PICTURE, ICON, ENGLISH = 3, 14, 1033
windows = ctypes.WinDLL("kernel32", use_last_error=True)
windows.BeginUpdateResourceW.argtypes, windows.BeginUpdateResourceW.restype = [wintypes.LPCWSTR, wintypes.BOOL], wintypes.HANDLE
windows.UpdateResourceW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD, ctypes.c_char_p, wintypes.DWORD]
windows.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]


def must(result: int) -> int:
    if not result:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


icon = (Path(__file__).resolve().parent.parent / "docs/icon.ico").read_bytes()
count = struct.unpack_from("<H", icon, 4)[0]
program = must(windows.BeginUpdateResourceW(str(Path(sys.argv[1]).resolve()), False))
# In a program, the list of pictures is the same as in the file, except that it has their numbers instead of their places.
pictures = icon[:6]
for number in range(1, count + 1):
    head, length, place = struct.unpack_from("<8sII", icon, 16 * number - 10)
    pictures += struct.pack("<8sIH", head, length, number)
    must(windows.UpdateResourceW(program, PICTURE, number, ENGLISH, icon[place:place + length], length))
must(windows.UpdateResourceW(program, ICON, 1, ENGLISH, pictures, len(pictures)))
must(windows.EndUpdateResourceW(program, False))
