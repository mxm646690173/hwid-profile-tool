"""Win32 dialog automation for EASY-HWID-SPOOFER, using ctypes only.

Sends WM_SETTEXT / BM_CLICK / BM_SETCHECK to the original GUI. It never
loads a driver and never communicates with a kernel component.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import platform
import sys

WM_SETTEXT = 0x000C
BM_CLICK = 0x00F5
BM_SETCHECK = 0x00F1
BST_CHECKED = 1

EDIT_IDS = {
    "disk_identify_serial": 1007,  # EDIT2
    "disk_product": 1023,          # EDIT5
    "disk_revision": 1024,         # EDIT6
    "disk_no_hook_serial": 1017,   # EDIT3
    "bios_vendor": 1025,           # EDIT7
    "bios_version": 1026,          # EDIT8
    "bios_date": 1027,             # EDIT9
    "bios_manufacturer": 1028,     # EDIT10
    "bios_product_name": 1029,     # EDIT11
    "bios_serial_number": 1030,    # EDIT12
    "gpu_uuid": 1019,              # EDIT4
    "mac_permanent": 1034,         # EDIT15
    "mac_current": 1036,           # EDIT17
}

DISK_KEYS = ("disk_identify_serial", "disk_product", "disk_revision")
BIOS_KEYS = ("bios_vendor", "bios_version", "bios_date",
             "bios_manufacturer", "bios_product_name", "bios_serial_number")
MAC_KEYS = ("mac_permanent", "mac_current")

CHECK_DISK_CUSTOM = 1008  # CHECK1 - applies disk fields
CHECK_MAC_CUSTOM = 1033   # CHECK8 - applies MAC fields
BUTTON_BIOS = 1018        # BUTTON7 - applies all BIOS fields
BUTTON_GPU = 1020         # BUTTON8 - applies GPU UUID
BUTTON_NOHOOK = 1016      # BUTTON6 - no-hook serial path

DEFAULT_TITLE = "硬件信息修改器 v1.0"

user32 = ctypes.WinDLL("user32", use_last_error=True) if sys.platform == "win32" else None


class FillError(RuntimeError):
    """Raised when the target GUI cannot be found or automated."""


def _check_windows() -> None:
    if user32 is None or platform.system() != "Windows":
        raise FillError("一键填充仅支持 Windows")


def find_dialog(title_filter: str = DEFAULT_TITLE) -> int:
    """Find exactly one top-level dialog whose title contains title_filter."""
    _check_windows()
    found: list[int] = []

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetDlgItem.restype = wintypes.HWND

    def callback(hwnd: int, _: int) -> bool:
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value != "#32770":
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        if title_filter not in buf.value:
            return True
        if not user32.GetDlgItem(hwnd, 1025):
            return True
        found.append(hwnd)
        return True

    proc = WNDENUMPROC(callback)
    user32.EnumWindows(proc, 0)
    if not found:
        raise FillError(f"没有找到目标窗口（请先打开原程序）：{title_filter}")
    if len(found) > 1:
        raise FillError(f"找到 {len(found)} 个匹配的窗口，请关闭多余窗口")
    return found[0]


def _send_message(hwnd: int, msg: int, wparam: int, lparam) -> None:
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                    wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = wintypes.LRESULT
    user32.SendMessageW(hwnd, msg, wparam, lparam)


def _set_text(hwnd: int, control_id: int, value: str) -> None:
    ctl = user32.GetDlgItem(hwnd, control_id)
    if not ctl:
        raise FillError(f"控件不存在：{control_id}")
    buffer = ctypes.c_wchar_p(value)
    _send_message(ctl, WM_SETTEXT, 0, ctypes.cast(buffer, wintypes.LPARAM).value)


def _click(hwnd: int, control_id: int) -> None:
    ctl = user32.GetDlgItem(hwnd, control_id)
    if ctl:
        _send_message(ctl, BM_CLICK, 0, None)


def _check(hwnd: int, control_id: int) -> None:
    ctl = user32.GetDlgItem(hwnd, control_id)
    if ctl:
        _send_message(ctl, BM_SETCHECK, BST_CHECKED, None)


def read_current(hwnd: int | None = None) -> dict[str, str]:
    """Read the values currently shown in the target dialog."""
    _check_windows()
    hwnd = hwnd or find_dialog()
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]

    values: dict[str, str] = {}
    for key, control_id in EDIT_IDS.items():
        ctl = user32.GetDlgItem(hwnd, control_id)
        if not ctl:
            continue
        length = user32.GetWindowTextLengthW(ctl)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(ctl, buf, length + 1)
        values[key] = buf.value
    return values


def fill(profile: dict[str, str], *, click_buttons: bool = True,
         title_filter: str = DEFAULT_TITLE) -> list[str]:
    """Fill fields in the running GUI; optionally click the apply controls."""
    hwnd = find_dialog(title_filter)
    applied: list[str] = []
    for key, control_id in EDIT_IDS.items():
        value = profile.get(key)
        if not value:
            continue
        _set_text(hwnd, control_id, value)
        applied.append(key)

    if click_buttons:
        if any(k in profile for k in DISK_KEYS):
            _check(hwnd, CHECK_DISK_CUSTOM)
        if "disk_no_hook_serial" in profile:
            _click(hwnd, BUTTON_NOHOOK)
        if any(k in profile for k in BIOS_KEYS):
            _click(hwnd, BUTTON_BIOS)
        if "gpu_uuid" in profile:
            _click(hwnd, BUTTON_GPU)
        if any(k in profile for k in MAC_KEYS):
            _check(hwnd, CHECK_MAC_CUSTOM)
    return applied
