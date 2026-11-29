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
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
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


def _get_dlg_item(hwnd: int, control_id: int) -> int:
    user32.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetDlgItem.restype = wintypes.HWND
    return user32.GetDlgItem(hwnd, control_id) or 0


def find_dialog(title_filter: str = DEFAULT_TITLE) -> int:
    """Find the top-level dialog with the upstream GUI's exact control layout.

    Matching by control IDs instead of a localized/garbled caption works for
    both ANSI and Unicode builds and any Windows code page.
    """
    _check_windows()
    found: list[tuple[int, str]] = []

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL

    def callback(hwnd: int, _: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value != "#32770":
            return True
        # Distinctive control set of the upstream dialog.
        if not all(_get_dlg_item(hwnd, cid) for cid in (1007, 1018, 1025, 1034, 1036)):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        found.append((hwnd, buf.value))
        return True

    proc = WNDENUMPROC(callback)
    user32.EnumWindows(proc, 0)
    if not found:
        raise FillError("没有找到目标窗口（请先打开 EASY-HWID-SPOOFER 的原程序）")
    if len(found) > 1:
        raise FillError(f"找到 {len(found)} 个匹配的窗口，请关闭多余窗口后再试")
    return found[0][0]


def _send_message(hwnd: int, msg: int, wparam: int, lparam: int = 0) -> int:
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                    wintypes.WPARAM, ctypes.c_ssize_t]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    return user32.SendMessageW(hwnd, msg, wparam, lparam)


def _read_text(hwnd: int, control_id: int) -> str:
    ctl = _get_dlg_item(hwnd, control_id)
    if not ctl:
        raise FillError(f"控件不存在：{control_id}")
    length = _send_message(ctl, WM_GETTEXTLENGTH, 0, 0)
    buf = ctypes.create_unicode_buffer(length + 1)
    _send_message(ctl, WM_GETTEXT, length + 1, ctypes.addressof(buf))
    return buf.value


def _set_text(hwnd: int, control_id: int, value: str) -> None:
    ctl = _get_dlg_item(hwnd, control_id)
    if not ctl:
        raise FillError(f"控件不存在：{control_id}")
    buffer = ctypes.create_unicode_buffer(value)
    _send_message(ctl, WM_SETTEXT, 0, ctypes.addressof(buffer))
    actual = _read_text(hwnd, control_id)
    if actual != value:
        raise FillError(
            f"写入控件 {control_id} 失败（期望 {value!r}，实际 {actual!r}）。"
            "若原程序以管理员身份运行，请同样以管理员身份运行本程序。"
        )


def _click(hwnd: int, control_id: int) -> None:
    ctl = _get_dlg_item(hwnd, control_id)
    if ctl:
        _send_message(ctl, BM_CLICK, 0, 0)


def _check(hwnd: int, control_id: int) -> None:
    ctl = _get_dlg_item(hwnd, control_id)
    if ctl:
        _send_message(ctl, BM_SETCHECK, BST_CHECKED, 0)


def read_current(hwnd: int | None = None) -> dict[str, str]:
    """Read the values currently shown in the target dialog."""
    _check_windows()
    hwnd = hwnd or find_dialog()
    return {key: _read_text(hwnd, cid) for key, cid in EDIT_IDS.items()}


def fill(profile: dict[str, str], *, click_buttons: bool = True,
         title_filter: str = DEFAULT_TITLE) -> list[str]:
    """Fill fields in the running GUI; optionally click the apply controls."""
    hwnd = find_dialog()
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
