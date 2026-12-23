"""Win32: lid / lock / wake events, taskbar flash, input time, event log, autostart, sound."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import datetime as dt
import re
import subprocess
import sys
import time
import uuid

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

user32 = ctypes.WinDLL("user32", use_last_error=True)
wtsapi = ctypes.WinDLL("wtsapi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class GUID(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_ubyte * 16)]


class POWERBROADCAST_SETTING(ctypes.Structure):
    _fields_ = [("PowerSetting", GUID), ("DataLength", w.DWORD), ("Data", ctypes.c_ubyte * 1)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.UINT), ("dwTime", w.DWORD)]


class FLASHWINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.UINT), ("hwnd", w.HWND), ("dwFlags", w.DWORD),
                ("uCount", w.UINT), ("dwTimeout", w.DWORD)]


user32.RegisterPowerSettingNotification.argtypes = [w.HANDLE, ctypes.POINTER(GUID), w.DWORD]
user32.RegisterPowerSettingNotification.restype = w.HANDLE
user32.UnregisterPowerSettingNotification.argtypes = [w.HANDLE]
user32.UnregisterPowerSettingNotification.restype = w.BOOL
user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
user32.GetLastInputInfo.restype = w.BOOL
user32.FlashWindowEx.argtypes = [ctypes.POINTER(FLASHWINFO)]
user32.FlashWindowEx.restype = w.BOOL
user32.SystemParametersInfoW.argtypes = [w.UINT, w.UINT, w.LPVOID, w.UINT]
user32.SystemParametersInfoW.restype = w.BOOL
user32.MessageBeep.argtypes = [w.UINT]
user32.MessageBeep.restype = w.BOOL
wtsapi.WTSRegisterSessionNotification.argtypes = [w.HWND, w.DWORD]
wtsapi.WTSRegisterSessionNotification.restype = w.BOOL
wtsapi.WTSUnRegisterSessionNotification.argtypes = [w.HWND]
wtsapi.WTSUnRegisterSessionNotification.restype = w.BOOL
user32.RegisterHotKey.argtypes = [w.HWND, ctypes.c_int, w.UINT, w.UINT]
user32.RegisterHotKey.restype = w.BOOL
user32.UnregisterHotKey.argtypes = [w.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = w.BOOL
kernel32.GetTickCount.argtypes = []
kernel32.GetTickCount.restype = w.DWORD

LID_GUID = uuid.UUID("BA3E0F4D-B817-4094-A2D1-D56379E6A0F3")
WM_POWERBROADCAST, PBT_POWERSETTINGCHANGE = 0x0218, 0x8013
PBT_APMSUSPEND, PBT_APMRESUMESUSPEND, PBT_APMRESUMEAUTOMATIC = 0x4, 0x7, 0x12
WM_WTSSESSION_CHANGE = 0x02B1
WTS_EVENTS = {0x5: "logon", 0x6: "logoff", 0x7: "lock", 0x8: "unlock"}
FLASHW_ALL, FLASHW_TIMERNOFG = 0x3, 0xC
SPI_GETCLIENTAREAANIMATION = 0x1042
MB_ICONASTERISK = 0x40
WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x4000
HOTKEY_MODS = ((MOD_CONTROL | MOD_ALT, "Ctrl+Alt"),                 # tried in order; the first free one wins
               (MOD_CONTROL | MOD_ALT | MOD_SHIFT, "Ctrl+Alt+Shift"))


class EventSink(QWidget):
    """Hidden window that owns the registrations, so flag changes on visible windows can't drop them."""
    event = Signal(str, float)
    hotkey = Signal(int)   # timer index

    def __init__(self):
        super().__init__(None)
        self.hwnd = int(self.winId())
        self._lid_seen = False
        g = GUID((ctypes.c_ubyte * 16)(*LID_GUID.bytes_le))
        self._lid = user32.RegisterPowerSettingNotification(self.hwnd, ctypes.byref(g), 0)
        self._wts = wtsapi.WTSRegisterSessionNotification(self.hwnd, 0)
        self._hotkeys: list[int] = []

    def register_hotkeys(self, count: int) -> list[str | None]:
        """System-wide Ctrl+Alt+1..count, falling back per key if another app holds it.
        Returns each key's label, or None where every choice was taken."""
        labels = []
        for i in range(count):
            label = None
            for mods, name in HOTKEY_MODS:
                if user32.RegisterHotKey(self.hwnd, i + 1, mods | MOD_NOREPEAT, ord("1") + i):
                    self._hotkeys.append(i + 1)
                    label = f"{name}+{i + 1}"
                    break
            labels.append(label)
        return labels

    def nativeEvent(self, event_type, message):
        msg = w.MSG.from_address(int(message))
        if msg.message == WM_POWERBROADCAST:
            if msg.wParam == PBT_POWERSETTINGCHANGE and msg.lParam:
                s = POWERBROADCAST_SETTING.from_address(msg.lParam)
                if uuid.UUID(bytes_le=bytes(s.PowerSetting.bytes)) == LID_GUID:
                    first, self._lid_seen = not self._lid_seen, True
                    if not first:  # the first message is the current state
                        self.event.emit("lid_open" if s.Data[0] == 1 else "lid_close", time.time())
            elif msg.wParam == PBT_APMSUSPEND:
                self.event.emit("sleep", time.time())
            elif msg.wParam in (PBT_APMRESUMESUSPEND, PBT_APMRESUMEAUTOMATIC):
                self.event.emit("wake", time.time())
        elif msg.message == WM_HOTKEY and msg.wParam in self._hotkeys:
            self.hotkey.emit(msg.wParam - 1)
        elif msg.message == WM_WTSSESSION_CHANGE and msg.wParam in WTS_EVENTS:
            self.event.emit(WTS_EVENTS[msg.wParam], time.time())
        return False, 0

    def unregister(self):
        for hid in self._hotkeys:
            user32.UnregisterHotKey(self.hwnd, hid)
        self._hotkeys = []
        if self._lid:
            user32.UnregisterPowerSettingNotification(self._lid)
            self._lid = None
        if self._wts:
            wtsapi.WTSUnRegisterSessionNotification(self.hwnd)
            self._wts = False


def flash(hwnd: int) -> None:
    """Flash the taskbar button until the window comes to the front."""
    info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, FLASHW_ALL | FLASHW_TIMERNOFG, 0, 0)
    user32.FlashWindowEx(ctypes.byref(info))


def animations_enabled() -> bool:
    on = w.BOOL(True)
    if not user32.SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(on), 0):
        return True
    return bool(on.value)


def last_input_time() -> float:
    """Epoch seconds of the last keyboard or mouse input."""
    li = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO))
    if not user32.GetLastInputInfo(ctypes.byref(li)):
        return 0.0
    idle_ms = (kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF
    return time.time() - idle_ms / 1000


def notify_sound() -> None:
    import winsound
    try:
        winsound.PlaySound("Notification.Default", winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except RuntimeError:
        user32.MessageBeep(MB_ICONASTERISK)


# System log
LOG_SOURCES = {
    ("Microsoft-Windows-Kernel-Power", 507): "wake",
    ("Microsoft-Windows-Kernel-Power", 506): "sleep",
    ("Microsoft-Windows-Kernel-Power", 42): "sleep",
    ("EventLog", 6006): "shutdown",
    ("Microsoft-Windows-Power-Troubleshooter", 1): "wake",
    ("Microsoft-Windows-Kernel-General", 12): "boot",
    ("Microsoft-Windows-Winlogon", 7001): "logon",
}
_EVENT_RE = re.compile(r"<Provider Name='([^']+)'.*?<EventID[^>]*>(\d+)</EventID>.*?SystemTime='([^']+)'", re.S)


def read_log(count: int = 40) -> list[tuple[str, float]]:
    """Recent sleep, wake, boot, shutdown and sign-in events from the System log, as (kind, epoch)."""
    clauses = " or ".join(f"(Provider[@Name='{p}'] and EventID={i})" for p, i in LOG_SOURCES)
    try:
        out = subprocess.run(
            ["wevtutil", "qe", "System", f"/c:{count}", "/rd:true", "/f:xml", f"/q:*[System[{clauses}]]"],
            capture_output=True, text=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return parse_log(out)


def parse_log(xml: str) -> list[tuple[str, float]]:
    events = []
    for provider, eid, stamp in _EVENT_RE.findall(xml):
        kind = LOG_SOURCES.get((provider, int(eid)))
        if kind:
            events.append((kind, _parse_time(stamp)))
    return events


def _parse_time(stamp: str) -> float:
    stamp = stamp.rstrip("Z")
    main, _, frac = stamp.partition(".")
    t = dt.datetime.strptime(main, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    return t.timestamp() + (float("0." + frac) if frac else 0.0)


# Start with Windows
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = sys.executable.replace("python.exe", "pythonw.exe")
    return f'"{pyw}" -m lidtime'


def get_autostart(name: str) -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, name)
            return True
    except OSError:
        return False


def set_autostart(name: str, on: bool) -> None:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(k, name)
            except FileNotFoundError:
                pass
