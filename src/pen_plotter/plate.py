"""Opens a file in OrcaSlicer through its own open-in-running-instance message.

No plugin API adds objects to the plate. On Windows, a second OrcaSlicer process hands
its files to the first with WM_COPYDATA (GUI/InstanceCheck.cpp). Sending the same message
to our own main window loads the file like a drag and drop. It is an internal route, so a
caller must fall back to telling the user where the file is.

A .gcode.3mf goes through Plater::load_files and open_3mf_file, the same path as File > Open.
The same route is in use in Motor Music, a sibling plugin.
"""
from __future__ import annotations

import ctypes  # at load: imported later, on a worker thread, it can raise a permission dialog
import sys
from ctypes import wintypes

WM_COPYDATA = 0x004A
_MARK = "Instance_Hash_Minor"
_COPYDATA_ID = 1
TITLE_CHARACTERS = 512


def escape_command_line(args: list) -> str:
    """Same quoting as Slic3r::escape_strings_cstyle."""
    out = []
    for arg in args:
        if arg and not any(c in arg for c in ' \t;\\"\r\n'):
            out.append(arg)
            continue
        body = arg.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "\\r").replace("\n", "\\n")
        out.append(f'"{body}"')
    return ";".join(out)


def _main_window():
    """user32 and OrcaSlicer's main window, or (user32, None). Windows only."""
    # A private handle, so these signatures do not affect anyone else's ctypes.windll.
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enum_proc, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
    user32.GetPropW.restype = wintypes.HANDLE

    own_process = kernel32.GetCurrentProcessId()
    found = []

    def check(hwnd, _lparam):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == own_process and user32.GetPropW(hwnd, _MARK):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(enum_proc(check), 0)
    return user32, (found[0] if found else None)


def window_title() -> str | None:
    """The main window's title, which names the open project or sliced file; None when it cannot be read.

    No plugin API tells whether a sliced file has loaded. In OrcaSlicer 2.5.3 the title became
    "pen_plotter_job.gcode - OrcaSlicer" in all six recorded loads, and kept the old
    project's name in the run where it did not (in-app runs of 2026-12-26)."""
    if sys.platform != "win32":
        return None
    user32, window = _main_window()
    if window is None:
        return None
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    text = ctypes.create_unicode_buffer(TITLE_CHARACTERS)
    user32.GetWindowTextW(window, text, TITLE_CHARACTERS)
    return text.value


def open_in_orca(path: str) -> bool:
    """True when the message was delivered. The load happens later, and only if OrcaSlicer's own
    question about the file gets the right answer: see window_title()."""
    if sys.platform != "win32":
        return False

    class CopyData(ctypes.Structure):
        _fields_ = [
            ("dwData", ctypes.c_size_t),
            ("cbData", wintypes.DWORD),
            ("lpData", ctypes.c_void_p),
        ]

    user32, window = _main_window()
    if window is None:
        return False
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p]
    user32.SendMessageW.restype = ctypes.c_ssize_t

    # The handler skips the first argument, which is normally the executable.
    text = ctypes.create_unicode_buffer(escape_command_line(["orca-slicer", path]))
    data = CopyData(_COPYDATA_ID, ctypes.sizeof(text), ctypes.cast(text, ctypes.c_void_p))
    user32.SendMessageW(window, WM_COPYDATA, 0, ctypes.byref(data))
    return True
