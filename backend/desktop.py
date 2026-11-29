"""Windows-native touches for the FORMATR window: Mica, title-bar theme, accent colour,
taskbar progress, flashing and toast notifications.

Everything here is best effort: on other platforms, older Windows builds, or if a call
fails, the functions quietly do nothing so the app still works.
"""
import ctypes
import os
import sys
import threading
from ctypes import wintypes

IS_WINDOWS = sys.platform == "win32"
WIN_BUILD = sys.getwindowsversion().build if IS_WINDOWS else 0
SUPPORTS_MICA = WIN_BUILD >= 22621          # Windows 11 22H2: DWMWA_SYSTEMBACKDROP_TYPE
AUMID = "JyotiPrakash769.FORMATR"            # identity used for notifications

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_MAINWINDOW = 2                        # Mica


# ---------------------------------------------------------------- accent colour
def accent_palette():
    """Windows accent colour shades as '#rrggbb' strings, or None.

    AccentPalette holds 8 RGBA entries: light3, light2, light1, base, dark1, dark2, dark3, (unused).
    """
    if not IS_WINDOWS:
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent") as key:
            data, _ = winreg.QueryValueEx(key, "AccentPalette")
        names = ["light3", "light2", "light1", "base", "dark1", "dark2", "dark3"]
        return {n: "#{:02x}{:02x}{:02x}".format(*data[i * 4:i * 4 + 3]) for i, n in enumerate(names)}
    except (OSError, ValueError, IndexError):
        return None


# ---------------------------------------------------------------- DWM (title bar, Mica)
def _dwm_set(hwnd: int, attribute: int, value: int):
    v = ctypes.c_int(value)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), attribute, ctypes.byref(v), ctypes.sizeof(v))


class _MARGINS(ctypes.Structure):
    _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int), ("top", ctypes.c_int), ("bottom", ctypes.c_int)]


def set_title_bar_dark(hwnd: int, dark: bool):
    if IS_WINDOWS and hwnd:
        _dwm_set(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)
        if SUPPORTS_MICA:
            _dwm_set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_MAINWINDOW)


def enable_mica(form) -> bool:
    """Show the Mica material behind a transparent WebView2 in a pywebview WinForms window."""
    if not (IS_WINDOWS and SUPPORTS_MICA):
        return False
    try:
        from System import Action
        from System.Drawing import Color

        def apply():
            hwnd = form.Handle.ToInt32()
            # Let DWM draw the backdrop across the whole client area...
            margins = _MARGINS(-1, -1, -1, -1)
            ctypes.windll.dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), ctypes.byref(margins))
            _dwm_set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_MAINWINDOW)
            # ...and make the form and the browser control see-through so it shows
            form.BackColor = Color.Black
            form.webview.DefaultBackgroundColor = Color.Transparent

        form.Invoke(Action(apply))
        return True
    except Exception:
        return False


# ---------------------------------------------------------------- taskbar (ITaskbarList3)
TBPF_NOPROGRESS, TBPF_INDETERMINATE, TBPF_NORMAL, TBPF_ERROR, TBPF_PAUSED = 0, 0x1, 0x2, 0x4, 0x8


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]

    def __init__(self, text):
        super().__init__()
        ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(self))


class Taskbar:
    """Minimal ITaskbarList3 wrapper via raw COM vtable calls (no extra dependencies)."""

    _CLSID = "{56FDF344-FD6D-11d0-958A-006097C9A090}"
    _IID = "{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}"

    def __init__(self):
        self._ptr = None
        self._lock = threading.Lock()

    def _get(self):
        if self._ptr is None and IS_WINDOWS:
            ctypes.windll.ole32.CoInitialize(None)
            ptr = ctypes.c_void_p()
            hr = ctypes.windll.ole32.CoCreateInstance(ctypes.byref(_GUID(self._CLSID)), None, 1,
                                                      ctypes.byref(_GUID(self._IID)), ctypes.byref(ptr))
            if hr == 0 and ptr.value:
                self._ptr = ptr
                self._call(3, ctypes.HRESULT)  # HrInit
        return self._ptr

    def _call(self, index, restype, *args):
        vtable = ctypes.cast(ctypes.cast(self._ptr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        fn = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *[type(a) for a in args])(vtable[index])
        return fn(self._ptr, *args)

    def set_progress(self, hwnd: int, fraction):
        """fraction 0..1 shows a green bar; None clears it."""
        try:
            with self._lock:
                if not self._get():
                    return
                h = wintypes.HWND(hwnd)
                if fraction is None:
                    self._call(10, ctypes.HRESULT, h, ctypes.c_int(TBPF_NOPROGRESS))  # SetProgressState
                else:
                    self._call(10, ctypes.HRESULT, h, ctypes.c_int(TBPF_NORMAL))
                    self._call(9, ctypes.HRESULT, h, ctypes.c_ulonglong(int(fraction * 1000)), ctypes.c_ulonglong(1000))
        except Exception:
            pass

    def set_error(self, hwnd: int):
        try:
            with self._lock:
                if self._get():
                    self._call(10, ctypes.HRESULT, wintypes.HWND(hwnd), ctypes.c_int(TBPF_ERROR))
                    self._call(9, ctypes.HRESULT, wintypes.HWND(hwnd), ctypes.c_ulonglong(1000), ctypes.c_ulonglong(1000))
        except Exception:
            pass


class _FLASHWINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]


def is_foreground(hwnd: int) -> bool:
    return IS_WINDOWS and ctypes.windll.user32.GetForegroundWindow() == hwnd


def flash(hwnd: int):
    """Flash the taskbar button until the window is focused (only if it isn't already)."""
    if IS_WINDOWS and hwnd and not is_foreground(hwnd):
        info = _FLASHWINFO(ctypes.sizeof(_FLASHWINFO), wintypes.HWND(hwnd), 0x2 | 0xC, 0, 0)  # TRAY | TIMERNOFG
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))


# ---------------------------------------------------------------- Explorer right-click menu
_MENU_KEY = r"Software\Classes\*\shell\FORMATR"

# (key, label, arguments, AppliesTo filter) — %1 is the clicked file
MENU_ITEMS = [
    ("01open", "Open in FORMATR", '"%1"', None),
    ("02jpg", "Convert to JPG", 'convert --to jpg --notify "%1"', "System.Kind:=picture"),
    ("03png", "Convert to PNG", 'convert --to png --notify "%1"', "System.Kind:=picture"),
    ("04pdf", "Convert to PDF", 'convert --to pdf --notify "%1"', None),
    ("05email", "Compress for email", 'preset email-photo --notify "%1"', "System.Kind:=picture"),
    ("06clean", "Remove location data", 'preset clean-photo --notify "%1"', "System.Kind:=picture"),
    ("07whatsapp", "Compress for WhatsApp (16 MB)", 'preset whatsapp-video --notify "%1"', "System.Kind:=video"),
    ("08mp3", "Extract audio as MP3", 'preset mp3 --notify "%1"', "System.Kind:=video"),
    ("09smallpdf", "Make PDF smaller", 'preset small-pdf --notify "%1"', 'System.FileExtension:=".pdf"'),
]


def app_exe():
    """Path of FORMATR.exe when running as the packaged app, else None."""
    return sys.executable if getattr(sys, "frozen", False) else None


def context_menu_installed() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, _MENU_KEY))
        return True
    except OSError:
        return False


def _delete_tree(root, path):
    import winreg
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    sub = winreg.EnumKey(k, 0)
                except OSError:
                    break
                _delete_tree(root, path + "\\" + sub)
        winreg.DeleteKey(root, path)
    except FileNotFoundError:
        pass


def set_context_menu(enable: bool, exe: str = None):
    """Add/remove the "FORMATR" submenu on every file's right-click menu (current user only)."""
    if not IS_WINDOWS:
        raise OSError("Only available on Windows.")
    import winreg
    _delete_tree(winreg.HKEY_CURRENT_USER, _MENU_KEY)
    if not enable:
        return
    exe = exe or app_exe()
    if not exe:
        raise ValueError("The right-click menu is available in the installed app.")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _MENU_KEY) as k:
        winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, "FORMATR")
        winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, f'"{exe}",0')
        winreg.SetValueEx(k, "SubCommands", 0, winreg.REG_SZ, "")
    for key, label, args, applies in MENU_ITEMS:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{_MENU_KEY}\shell\{key}") as k:
            winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, label)
            if applies:
                winreg.SetValueEx(k, "AppliesTo", 0, winreg.REG_SZ, applies)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{_MENU_KEY}\shell\{key}\command") as k:
            winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f'"{exe}" {args}')
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)  # refresh Explorer


# ---------------------------------------------------------------- notifications
def register_aumid(icon_path: str):
    """Register FORMATR's notification identity (name + icon) for the current user."""
    if not IS_WINDOWS:
        return
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{AUMID}") as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "FORMATR")
            if icon_path and os.path.exists(icon_path):
                winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, icon_path)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(AUMID))
    except OSError:
        pass


def notify(title: str, body: str, folder: str = None, file_path: str = None):
    """Windows toast with optional 'Show file' / 'Open folder' buttons (they open Explorer)."""
    if not IS_WINDOWS:
        return
    try:
        from pathlib import Path
        from windows_toasts import InteractableWindowsToaster, Toast, ToastButton
        actions = []
        if file_path and os.path.exists(file_path):
            actions.append(ToastButton("Open", launch=Path(file_path).as_uri()))
        has_folder = bool(folder and os.path.isdir(folder))
        if has_folder:
            actions.append(ToastButton("Open folder", launch=Path(folder).as_uri()))
        toast = Toast([title, body], actions=actions,
                      launch_action=Path(folder).as_uri() if has_folder else None)
        InteractableWindowsToaster("FORMATR", notifierAUMID=AUMID).show_toast(toast)
    except Exception:
        pass
