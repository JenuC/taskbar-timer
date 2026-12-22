"""Milestone 0 throwaway: print live lid / lock / unlock / power events. Ctrl+C or close after ~10 min."""
import ctypes, ctypes.wintypes as w, datetime, sys, threading, time, uuid

user32 = ctypes.WinDLL("user32", use_last_error=True)
wtsapi = ctypes.WinDLL("wtsapi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", w.HINSTANCE), ("hIcon", w.HICON),
                ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH), ("lpszMenuName", w.LPCWSTR),
                ("lpszClassName", w.LPCWSTR)]

class GUID(ctypes.Structure):
    _fields_ = [("bytes", ctypes.c_ubyte * 16)]

class POWERBROADCAST_SETTING(ctypes.Structure):
    _fields_ = [("PowerSetting", GUID), ("DataLength", w.DWORD), ("Data", ctypes.c_ubyte * 1)]

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.UINT), ("dwTime", w.DWORD)]

user32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = w.ATOM
user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
user32.CreateWindowExW.restype = w.HWND
user32.RegisterPowerSettingNotification.argtypes = [w.HANDLE, ctypes.POINTER(GUID), w.DWORD]
user32.RegisterPowerSettingNotification.restype = w.HANDLE
user32.UnregisterPowerSettingNotification.argtypes = [w.HANDLE]
user32.UnregisterPowerSettingNotification.restype = w.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
user32.GetMessageW.restype = w.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(w.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
user32.GetLastInputInfo.restype = w.BOOL
wtsapi.WTSRegisterSessionNotification.argtypes = [w.HWND, w.DWORD]
wtsapi.WTSRegisterSessionNotification.restype = w.BOOL
wtsapi.WTSUnRegisterSessionNotification.argtypes = [w.HWND]
wtsapi.WTSUnRegisterSessionNotification.restype = w.BOOL
kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
kernel32.GetModuleHandleW.restype = w.HMODULE
kernel32.GetTickCount.restype = w.DWORD

LID_GUID = uuid.UUID("BA3E0F4D-B817-4094-A2D1-D56379E6A0F3")
CONSOLE_GUID = uuid.UUID("6FE69556-704A-47A0-8F24-C28D936FDA47")  # GUID_CONSOLE_DISPLAY_STATE
GUIDS = {LID_GUID: "lid", CONSOLE_GUID: "display"}
PBT = {0x4: "suspend", 0x7: "resume-suspend", 0x12: "resume-automatic", 0xA: "power-status"}
WTS = {0x1: "console-connect", 0x2: "console-disconnect", 0x5: "logon", 0x6: "logoff",
       0x7: "LOCK", 0x8: "UNLOCK"}

def log(msg):
    line = f"{datetime.datetime.now():%H:%M:%S}  {msg}"
    print(line, flush=True)
    with open(LOGFILE, "a") as f:
        f.write(line + "\n")

def wndproc(hwnd, msg, wp, lp):
    if msg == 0x0218:
        if wp == 0x8013:
            s = ctypes.cast(lp, ctypes.POINTER(POWERBROADCAST_SETTING)).contents
            g = uuid.UUID(bytes_le=bytes(s.PowerSetting.bytes))
            log(f"POWERSETTING {GUIDS.get(g, g)} = {s.Data[0]}")
        else:
            log(f"POWERBROADCAST {PBT.get(wp, hex(wp))}")
    elif msg == 0x02B1:
        log(f"SESSION {WTS.get(wp, hex(wp))}")
    return user32.DefWindowProcW(hwnd, msg, wp, lp)

def idle_watch():
    last = None
    while True:
        li = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO))
        user32.GetLastInputInfo(ctypes.byref(li))
        idle = (kernel32.GetTickCount() - li.dwTime) / 1000
        if last is not None and last > 20 and idle < 2:
            log(f"input after {last:.0f}s idle")
        last = idle
        time.sleep(1)

LOGFILE = sys.argv[1] if len(sys.argv) > 1 else "events.log"
proc = WNDPROC(wndproc)
hinst = kernel32.GetModuleHandleW(None)
wc = WNDCLASSW(lpfnWndProc=proc, hInstance=hinst, lpszClassName="LidtimeProbe")
user32.RegisterClassW(ctypes.byref(wc))
hwnd = user32.CreateWindowExW(0, "LidtimeProbe", "probe", 0, 0, 0, 0, 0, None, None, hinst, None)
handles = []
for g in GUIDS:
    gg = GUID((ctypes.c_ubyte * 16)(*g.bytes_le))
    h = user32.RegisterPowerSettingNotification(hwnd, ctypes.byref(gg), 0)
    log(f"registered {GUIDS[g]}: {bool(h)}")
    handles.append(h)
log(f"registered WTS: {bool(wtsapi.WTSRegisterSessionNotification(hwnd, 0))}")
threading.Thread(target=idle_watch, daemon=True).start()
msg = w.MSG()
try:
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
finally:
    for h in handles:
        user32.UnregisterPowerSettingNotification(h)
    wtsapi.WTSUnRegisterSessionNotification(hwnd)
