# FORMATR

**Local-first universal file converter for Windows.**

FORMATR converts images, documents, spreadsheets, audio, video, archives and developer files entirely on your PC. Nothing is uploaded, nothing is tracked. It looks and feels like a Windows 11 app: Mica background, your accent colour, light and dark themes, taskbar progress and notifications.

<p align="center">
  <img src="docs/screenshots/home-light.png" alt="FORMATR Home screen in light mode with pinned tools" width="49%">
  <img src="docs/screenshots/images-dark.png" alt="FORMATR Images tools in dark mode" width="49%">
</p>

## 📥 Download

Get the **[latest release](../../releases/latest)**:

*   **`FORMATR_Setup_x.y.z.exe` (recommended)**: installs for your user (no admin rights), adds a Start menu entry, an uninstaller, and **"Convert with FORMATR"** when you right-click a file in File Explorer (on Windows 11 it's under *Show more options*).
*   **`FORMATR_Windows.zip`**: portable. Unzip anywhere and run `FORMATR.exe`.

Requires Windows 10 (1809) or later with the Microsoft Edge WebView2 runtime, which is built into Windows 11. FFmpeg is included, so audio and video work out of the box.

---

## ⚡ Features
*   **🖼️ Images**: Convert (PNG, JPG, WEBP, BMP, TIFF, GIF, ICO; reads HEIC and SVG), compress to a target size, resize, and turn images into PDF or Word.
*   **📄 Documents**: Compress PDFs, PDF → images, Word → PDF/images (uses Word, or LibreOffice), extract images, PowerPoint images/text/summary, Markdown → PDF, HTML → PDF.
*   **📊 Data**: CSV ↔ Excel ↔ JSON, upgrade XLS to XLSX.
*   **🧑‍💻 Developer**: JSON/YAML/XML/TOML conversion, `.env` checks and conversion, beautify/minify JS/CSS/HTML, Base64, and a code translator powered by Claude (bring your own Anthropic API key).
*   **🎵 Audio / 🎬 Video**: Convert formats, extract a video's soundtrack, make GIFs, with real progress and a Cancel button.
*   **🗜️ Archives**: Repack ZIP/TAR/TAR.GZ, 7z → ZIP.
*   **📚 Batch conversion**: Drop many files on any tool, or on Home, and convert them in one go.
*   **✨ Smart Home screen**: Drop files anywhere in the window and FORMATR suggests the tools that fit them. Pin your favourite tools to Home.
*   **🔎 Search**: Press Ctrl+K and type a tool name or file type ("gif", "heic", "compress pdf").
*   **🖼️ See the result**: Every result shows a preview and the before/after size. Compression tools have a before/after slider with zoom, so you can judge quality.
*   **🪟 Native Windows feel**: Real Mica backdrop and a title bar that matches the app theme (Windows 11). The app follows your Windows accent colour and uses Windows' own icons. Long jobs show progress on the taskbar button, and you get a notification when a conversion finishes in the background. High-contrast themes are supported.
*   **⚙️ Settings**: Theme, accent colour, output folder, update check, API key, welcome tour.

### 🔒 Privacy
Files are converted on your PC. FORMATR only goes online for two optional things:
*   **Update check**: asks GitHub for the latest release number when the app starts. You can turn it off in Settings.
*   **Code translator**: sends the code you paste to Anthropic, only when you press Translate with your own API key.

The local conversion server only accepts requests from FORMATR's own window, so websites can't drive it.

## 💻 Run from Source
1.  Install Python 3.12 and clone the repo.
2.  Install dependencies and FFmpeg:
    ```bash
    pip install -r requirements.txt
    python utils/download_ffmpeg.py
    ```
3.  Run the app:
    ```bash
    python run_app.py [optional-file-to-open]
    ```
Word → PDF needs Microsoft Word or LibreOffice installed.

## 🧪 Tests
```bash
python -m unittest discover -s tests -t .
```
The tests start the real server with a temporary settings and output folder. They also run on GitHub Actions for every push and pull request.

## 📦 Build & Release
*   **App folder + ZIP:** `python build_app.py --zip` creates `dist/FORMATR` and `dist/FORMATR_Windows.zip`.
*   **Installer:** with [Inno Setup 6](https://jrsoftware.org/isinfo.php), run `iscc /DAppVersion=2.1.0 installer\formatr.iss`.
*   **Publishing:** set `VERSION` in `backend/main.py`, then push a matching tag (`git tag v2.1.0 && git push origin v2.1.0`). The **Release** workflow tests, builds the ZIP and installer, and publishes them. To sign the app and installer (which removes the SmartScreen warning), add Azure Trusted Signing secrets (`AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `SIGNING_ENDPOINT`, `SIGNING_ACCOUNT`, `SIGNING_PROFILE`); without them, releases are unsigned.

## License
MIT. Releases bundle [FFmpeg](https://ffmpeg.org) (GPL build from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds)) under its own license; see `THIRD_PARTY_NOTICES.txt` in the app folder.
