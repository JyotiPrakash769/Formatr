"""Build the FORMATR Windows app.

    python build_app.py          -> dist/FORMATR (folder with FORMATR.exe)
    python build_app.py --zip    -> also dist/FORMATR_Windows.zip

Downloads FFmpeg on first run (utils/download_ffmpeg.py). The installer is built from
the folder by installer/formatr.iss (Inno Setup), locally or in GitHub Actions.
"""
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "dist", "FORMATR")


def app_version() -> str:
    with open(os.path.join(ROOT, "backend", "main.py"), encoding="utf-8") as f:
        return re.search(r'VERSION = "([^"]+)"', f.read()).group(1)


def build():
    from utils.download_ffmpeg import download_ffmpeg
    download_ffmpeg()

    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name=FORMATR",
        "--windowed",
        "--icon=frontend/logo.png",
        "--add-data=frontend;frontend",
        # FFmpeg: only ffmpeg.exe is used (no ffprobe), plus its license
        "--add-data=backend/bin/ffmpeg.exe;backend/bin",
        "--add-data=backend/bin/FFMPEG_LICENSE.txt;backend/bin",
        # Uvicorn loads these dynamically
        "--hidden-import=uvicorn.logging",
        "--hidden-import=uvicorn.loops.auto",
        "--hidden-import=uvicorn.protocols.http.auto",
        "--hidden-import=uvicorn.lifespan.on",
        "--hidden-import=uvicorn.lifespan.off",
        # Window: pywebview on Edge WebView2 (pythonnet)
        "--hidden-import=webview.platforms.edgechromium",
        "--hidden-import=clr",
        # Converters imported lazily or with data files
        "--hidden-import=xhtml2pdf",
        "--hidden-import=reportlab.graphics.barcode.code128",
        "--hidden-import=reportlab.graphics.barcode.code39",
        "--hidden-import=reportlab.graphics.barcode.usps",
        "--hidden-import=tomli",
        "--collect-all=backend",
        "--collect-all=pillow_heif",
        "--collect-all=xhtml2pdf",
        "--collect-all=reportlab",
        "--collect-all=openpyxl",
        "--collect-all=py7zr",
        "--hidden-import=pymupdf",
        "--collect-data=anthropic",
        # Windows notifications (WinRT projections are loaded dynamically)
        "--collect-all=windows_toasts",
        "--collect-all=winrt",
        "--collect-all=rawpy",
        "--hidden-import=pyzipper",
        "--hidden-import=backend.tool_ops",
        "--hidden-import=backend.api_ops",
        # Not used by the app; keep them out even if installed in the environment
        "--exclude-module=PySide6",
        "--exclude-module=shiboken6",
        "--exclude-module=tkinter",
        "--exclude-module=matplotlib",
        "--exclude-module=pandas",
        # PyMuPDF's optional AI layout add-on (not used) drags in onnxruntime + numpy
        "--exclude-module=pymupdf.layout",
        "--exclude-module=onnxruntime",
        "run_app.py",
    ]
    print("Running:", " ".join(args))
    subprocess.check_call(args, cwd=ROOT)
    write_notices()
    make_icon()
    print("Build complete. Output in dist/FORMATR")


def make_icon():
    """dist/formatr.ico (multi-size) for the installer."""
    from PIL import Image
    img = Image.open(os.path.join(ROOT, "frontend", "logo.png")).convert("RGBA")
    img.save(os.path.join(ROOT, "dist", "formatr.ico"),
             sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])


def write_notices():
    """THIRD_PARTY_NOTICES.txt next to FORMATR.exe (FFmpeg is GPL; we must ship its license)."""
    ffmpeg = os.path.join(ROOT, "backend", "bin", "ffmpeg.exe")
    version = subprocess.run([ffmpeg, "-hide_banner", "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    with open(os.path.join(ROOT, "backend", "bin", "FFMPEG_LICENSE.txt"), encoding="utf-8", errors="replace") as f:
        ffmpeg_license = f.read().strip()
    text = f"""FORMATR {app_version()} - Third-party notices
=========================================

FORMATR itself is released under the MIT License:
https://github.com/JyotiPrakash769/Formatr

This package also contains third-party software distributed under its own license.

FFmpeg (_internal/backend/bin/ffmpeg.exe)
-----------------------------------------
{version}
Windows build from BtbN/FFmpeg-Builds (win64, GPL variant):
  https://github.com/BtbN/FFmpeg-Builds
FFmpeg is licensed under the GNU General Public License version 3 (this build enables
GPL components). FFmpeg is a separate program that FORMATR runs; it is not linked into
FORMATR.
Corresponding source code:
  FFmpeg:  https://git.ffmpeg.org/ffmpeg.git  (and https://ffmpeg.org/download.html)
  Build scripts and versions of included libraries: https://github.com/BtbN/FFmpeg-Builds

pywebview (BSD-3-Clause) and pythonnet (MIT) provide the app window, which uses the
Microsoft Edge WebView2 runtime that is part of Windows.

Other Python libraries (FastAPI, Uvicorn, Pillow, PyMuPDF, openpyxl, python-pptx, py7zr,
xhtml2pdf, ReportLab, the Anthropic SDK and others) are included under their respective
licenses; see the license files inside the _internal folder.

=====================================================================
FFmpeg license (as shipped with the build):

{ffmpeg_license}
"""
    with open(os.path.join(DIST, "THIRD_PARTY_NOTICES.txt"), "w", encoding="utf-8") as f:
        f.write(text)


def make_zip() -> str:
    path = os.path.join(ROOT, "dist", "FORMATR_Windows.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for folder, _, files in os.walk(DIST):
            for name in files:
                full = os.path.join(folder, name)
                z.write(full, os.path.relpath(full, os.path.dirname(DIST)))
    print(f"Created {path} ({os.path.getsize(path) / 1e6:.0f} MB)")
    return path


if __name__ == "__main__":
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
    build()
    if "--zip" in sys.argv:
        make_zip()
