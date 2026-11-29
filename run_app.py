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

    def choose_folder(self, start_dir: str = ""):
        import webview
        result = webview.windows[0].create_file_dialog(
            webview.FileDialog.FOLDER,
            directory=start_dir if start_dir and os.path.isdir(start_dir) else "",
        )
        return result[0] if result else None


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

    webview.create_window(
        "FORMATR",
        f"http://127.0.0.1:{port}/",
        width=1200,
        height=820,
        min_size=(640, 480),
        js_api=JsApi(),
        background_color="#202020" if system_uses_dark_theme() else "#f3f3f3",
    )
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
