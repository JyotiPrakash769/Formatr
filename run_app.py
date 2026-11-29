"""FORMATR desktop launcher.

Starts the local conversion server on a random loopback port and shows the UI in a
native window using Microsoft Edge WebView2 (built into Windows 11), via pywebview.

Usage: FORMATR.exe [file]   - a file argument (e.g. from Explorer's "Convert with FORMATR")
                              opens on the Home screen with matching tools.
"""
import os
import sys
import socket
import threading
import time
import traceback

# Command line / right-click menu: FORMATR.exe convert --to jpg file ... (no window)
if len(sys.argv) > 1 and sys.argv[1] in {"convert", "preset", "run", "formats", "presets", "help", "--help", "-h"}:
    from backend.cli import main as cli_main
    sys.exit(cli_main(sys.argv[1:]))

# Tell the backend it runs inside the desktop window, and which file (if any) to open.
# Must happen before the backend is imported.
os.environ["FORMATR_DESKTOP"] = "1"
if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
    os.environ["FORMATR_OPEN_FILE"] = os.path.abspath(sys.argv[1])

# A windowed (no console) build has no stdout/stderr; uvicorn's logging needs them.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

from backend.settings import config_dir

LOG_FILE = os.path.join(config_dir(), "formatr.log")


def log_error(msg: str):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for_port(port: int, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def system_uses_dark_theme() -> bool:
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return value == 0
    except OSError:
        return False


class JsApi:
    """Functions the page can call as window.pywebview.api.<name>()."""

    def __init__(self):
        from backend import desktop
        self._desktop = desktop
        self._taskbar = desktop.Taskbar()
        self.mica = False

    @staticmethod
    def _hwnd() -> int:
        import webview
        try:
            return webview.windows[0].native.Handle.ToInt32()
        except Exception:
            return 0

    def open_files(self, multiple: bool = True, accept: str = ""):
        """Native Open dialog. Returns [{name, size, path}] so files are used in place (no copy)."""
        import webview
        exts = [e.strip().lstrip("*.").lower() for e in (accept or "").split(",") if e.strip().startswith(".")]
        types = (f"Supported files ({';'.join('*.' + e for e in exts)})", "All files (*.*)") if exts else ("All files (*.*)",)
        result = webview.windows[0].create_file_dialog(webview.FileDialog.OPEN, allow_multiple=bool(multiple),
                                                       file_types=types) or []
        return [{"name": os.path.basename(p), "size": os.path.getsize(p), "path": p} for p in result if os.path.isfile(p)]

    def take_dropped(self):
        """Real paths of the files in the latest drop (WebView2 doesn't give them to the page)."""
        items, self.dropped = getattr(self, "dropped", []), []
        return items

    def choose_folder(self, start_dir: str = ""):
        import webview
        result = webview.windows[0].create_file_dialog(
            webview.FileDialog.FOLDER,
            directory=start_dir if start_dir and os.path.isdir(start_dir) else "",
        )
        return result[0] if result else None

    def window_info(self):
        return {"mica": self.mica}

    def set_theme(self, dark: bool):
        """Match the native title bar to the theme chosen in the app."""
        self._desktop.set_title_bar_dark(self._hwnd(), bool(dark))

    def set_progress(self, fraction=None):
        """Taskbar progress: 0..1, or None to clear."""
        self._taskbar.set_progress(self._hwnd(), None if fraction is None else float(fraction))

    def set_error(self):
        self._taskbar.set_error(self._hwnd())

    def finished(self, title: str, body: str, filename: str = ""):
        """A conversion finished: flash the taskbar and show a notification if FORMATR isn't in front."""
        hwnd = self._hwnd()
        if self._desktop.is_foreground(hwnd):
            return False
        from backend import api
        folder = api.OUTPUT_DIR
        file_path = os.path.join(folder, os.path.basename(filename)) if filename else None
        self._desktop.flash(hwnd)
        self._desktop.notify(title, body, folder=folder, file_path=file_path)
        return True


def main():
    import uvicorn
    import webview

    try:
        from backend.main import app
    except Exception:
        log_error("Import error:\n" + traceback.format_exc())
        raise

    port = free_port()

    def serve():
        try:
            uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", use_colors=False)
        except Exception:
            log_error("Server error:\n" + traceback.format_exc())

    threading.Thread(target=serve, daemon=True).start()
    if not wait_for_port(port):
        log_error("Server did not start within 20 seconds")

    from backend import desktop
    bundle = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    desktop.register_aumid(os.path.join(bundle, "frontend", "logo.png"))

    js_api = JsApi()
    window = webview.create_window(
        "FORMATR",
        f"http://127.0.0.1:{port}/",
        width=1200,
        height=820,
        min_size=(640, 480),
        js_api=js_api,
        background_color="#202020" if system_uses_dark_theme() else "#f3f3f3",
    )

    def on_shown():
        # Real Windows 11 Mica behind the (transparent) page
        js_api.mica = desktop.enable_mica(window.native)

    def on_drop(e):
        # pywebview exposes the full path of dropped files to Python only
        files = (e.get("dataTransfer") or {}).get("files") or []
        js_api.dropped = [{"name": f.get("name"), "size": f.get("size"), "path": f.get("pywebviewFullPath")}
                          for f in files if f.get("pywebviewFullPath")]

    def on_loaded():
        from webview.dom import DOMEventHandler
        try:
            window.dom.document.events.drop += DOMEventHandler(on_drop, False, False)
        except Exception:
            log_error("Drop handler:\n" + traceback.format_exc())

    window.events.shown += on_shown
    window.events.loaded += on_loaded

    # Watched folders run while the app is open; tell the user what was converted
    from backend import watch

    def watched(done):
        ok = [d for d in done if not d[3]]
        if ok:
            name = os.path.basename(ok[0][2][0]) if ok[0][2] else os.path.basename(ok[0][1])
            body = f"Saved {name}" if len(ok) == 1 else f"{len(ok)} new files converted"
            desktop.notify("Watched folder", body, folder=os.path.dirname(ok[0][2][0]) if ok[0][2] else None)
        for w, path, _, err in done:
            if err:
                desktop.notify("Watched folder: couldn't convert", f"{os.path.basename(path)}: {err[:150]}")

    watch.start(watched)
    # private_mode=False + storage_path keep the theme, recent list etc. between launches
    webview.start(
        gui="edgechromium",
        private_mode=False,
        storage_path=os.path.join(config_dir(), "webview"),
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error("Fatal error:\n" + traceback.format_exc())
        sys.exit(1)
