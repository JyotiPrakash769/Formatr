# FORMATR

**Local-first universal file converter for Windows.**

FORMATR converts images, documents, e-books, spreadsheets, databases, audio, video, subtitles and archives entirely on your PC. Drop any file, pick what it should become, and FORMATR finds the route, even across several steps (EPUB → PDF → Word). Nothing is uploaded, nothing is tracked. It looks and feels like a Windows 11 app: Mica background, your accent colour, light and dark themes, taskbar progress and notifications.

<p align="center">
  <img src="docs/screenshots/convert-light.png" alt="Convert anything: drop a file and choose its new format" width="49%">
  <img src="docs/screenshots/pdf-dark.png" alt="PDF toolkit in dark mode" width="49%">
</p>

## 📥 Download

Get the **[latest release](../../releases/latest)**:

*   **`FORMATR_Setup_x.y.z.exe` (recommended)**: installs for your user (no admin rights), adds a Start menu entry, an uninstaller, and a **FORMATR menu when you right-click a file** in File Explorer: convert to JPG/PNG/PDF, compress for email or WhatsApp, remove photo location data, extract MP3 and more, without opening the app (on Windows 11 it's under *Show more options*).
*   **`FORMATR_Windows.zip`**: portable. Unzip anywhere and run `FORMATR.exe`.

Requires Windows 10 (1809) or later with the Microsoft Edge WebView2 runtime, which is built into Windows 11. FFmpeg is included, so audio and video work out of the box.

---

## ⚡ Features
*   **🔁 Convert anything**: One picker for every format. FORMATR reads the file's real type (a `.jpg` that is really WebP is handled correctly) and chains converters when needed.
*   **🖼️ Images**: PNG, JPG, WEBP, **AVIF**, BMP, TIFF, GIF, ICO; reads HEIC, SVG, **Photoshop PSD** and **camera RAW** (CR2, CR3, NEF, ARW, DNG…). Compress to a size, resize, **remove GPS/camera data**.
*   **📕 PDF toolkit**: Merge (PDFs and images), split, rotate, reorder/delete pages, page numbers, watermark, **password protect / unlock**, PDF → Word, PDF → text, compress.
*   **📄 Documents**: **Word, Excel, PowerPoint, ODT/ODS/ODP and RTF → PDF** (Microsoft Office or LibreOffice), **e-books (EPUB, MOBI, FB2, CBZ, XPS) → PDF**, **text recognition (OCR)** to text or a searchable PDF using Windows' built-in OCR, Markdown/HTML → PDF.
*   **📊 Data**: CSV ↔ TSV ↔ Excel ↔ JSON ↔ YAML ↔ XML, every Excel sheet at once, **SQLite databases → Excel/CSV**.
*   **🎬 Video**: **Compress to a size** (10 MB Discord, 16 MB WhatsApp, 25 MB email), **trim**, change resolution, remove sound, save frames, convert, extract audio, GIFs, **SRT ↔ VTT subtitles**.
*   **🎵 Audio**: Convert, **trim**, **even out volume**, change quality, **remove silence**.
*   **🗜️ Archives**: **Create ZIP/7z/TAR.GZ with optional password**, **extract anything** including RAR and password-protected ZIP/7z, repack.
*   **🧑‍💻 Developer**: Config conversion, `.env` tools, beautify/minify JS/CSS/HTML, Base64, and a code translator powered by Claude (bring your own Anthropic API key).
*   **⚡ Fast with big files**: In the app, files are converted where they are, with no copying, so a 4 GB video doesn't need 4 GB of extra space. Batches convert several files at once.
*   **🎛️ Presets**: Built-in ones ("Video for WhatsApp", "Photo for email", "Searchable PDF"…) and your own: save any tool's settings and reuse them.
*   **📁 Watched folders**: While FORMATR is open, new files in a folder are converted automatically with a preset (for example, phone photos HEIC → JPG).
*   **🕘 History**: Everything converted, from the app, the right-click menu, the command line or watched folders. **Convert again** with one click.
*   **⬆️ One-click updates**: The installed app downloads and installs new versions itself, checking GitHub's checksum.
*   **✨ Smart Home screen**: Drop files anywhere in the window and FORMATR suggests the tools that fit them. Pin your favourite tools to Home.
*   **🔎 Search**: Press Ctrl+K and type a tool name or file type ("gif", "heic", "compress pdf").
*   **🖼️ See the result**: Every result shows a preview and the before/after size. Compression tools have a before/after slider with zoom, so you can judge quality.
*   **🪟 Native Windows feel**: Real Mica backdrop and a title bar that matches the app theme (Windows 11). The app follows your Windows accent colour and uses Windows' own icons. Long jobs show progress on the taskbar button, and you get a notification when a conversion finishes in the background. High-contrast themes are supported.
*   **⚙️ Settings**: Theme, accent colour, output folder, right-click menu, watched folders, presets, update check, API key, welcome tour.

## ⌨️ Command line
`FORMATR.exe` also works from a terminal (results go to your output folder unless you pass `--out`):
```powershell
FORMATR.exe convert --to jpg photo.heic another.heic
FORMATR.exe preset whatsapp-video clip.mp4
FORMATR.exe run pdf-merge a.pdf b.pdf --param name=joined
FORMATR.exe formats book.epub
FORMATR.exe presets
```

### 🔒 Privacy
Files are converted on your PC. FORMATR only goes online for three optional things:
*   **Update check**: asks GitHub for the latest release number when the app starts. You can turn it off in Settings.
*   **Code translator**: sends the code you paste to Anthropic, only when you press Translate with your own API key.
*   **Updates**: when you press *Update now*, downloads the installer from this repository's GitHub releases.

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
