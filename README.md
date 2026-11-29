# FORMATR

**Local-first universal file converter for Windows.**

FORMATR converts images, documents, spreadsheets, audio, video, archives and developer files entirely on your PC. Nothing is uploaded, nothing is tracked. Version 2.0 has a Windows 11 Fluent design with light and dark themes.

## 📥 Download

### **[Windows app (.zip)](../../releases/latest)**
No installation required.
1.  Open the **[latest release](../../releases/latest)**.
2.  Download `FORMATR_Windows.zip`.
3.  Unzip it anywhere and run `FORMATR.exe`.

FFmpeg is included, so audio and video conversion work out of the box.

---

## ⚡ Features
*   **🖼️ Images**: Convert (PNG, JPG, WEBP, BMP, TIFF, GIF, ICO; reads HEIC and SVG), compress to a target size, resize, and turn images into PDF or Word.
*   **📄 Documents**: Compress PDFs, PDF → images, Word → PDF/images, extract images, PowerPoint images/text/summary, Markdown → PDF, HTML → PDF.
*   **📊 Data**: CSV ↔ Excel ↔ JSON, upgrade XLS to XLSX.
*   **🧑‍💻 Developer**: JSON/YAML/XML/TOML conversion, `.env` checks and conversion, beautify/minify JS/CSS/HTML, Base64.
*   **🎵 Audio / 🎬 Video**: Convert formats, extract a video's soundtrack, make GIFs.
*   **🗜️ Archives**: Repack ZIP/TAR/TAR.GZ, 7z → ZIP.
*   **✨ Smart Home screen**: Drop any file and FORMATR suggests the tools that fit it.
*   **🔒 Privacy**: All processing happens **locally** on your machine.

## 🛠️ Requirements (For Source Run)
If you are running from source (Python):
*   **Python 3.10+**
*   **FFmpeg**: Required for audio/video. Run `python utils/download_ffmpeg.py` to fetch it into `backend/bin`, or install it on your PATH.
*   **Microsoft Word** (or LibreOffice): Required for Word → PDF/images.

## 💻 Run from Source
1.  Clone the repo.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Run the app:
    ```bash
    python run_app.py
    ```

## 📦 Build Instructions
To build your own `FORMATR.exe` (downloads FFmpeg if needed and installs PyInstaller):
```bash
python build_app.py
```
The app is created in `dist/FORMATR`.

## License
MIT. The Windows release bundles [FFmpeg](https://ffmpeg.org) (GPL build from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds)), which is distributed under its own license; see `THIRD_PARTY_NOTICES.txt` in the release ZIP.
