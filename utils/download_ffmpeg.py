"""Download FFmpeg for Windows into backend/bin (used for audio/video conversion).

Only ffmpeg.exe is needed (FORMATR never calls ffprobe), plus FFmpeg's license text,
which is shipped with the app.
"""
import io
import os
import zipfile

import requests

FFMPEG_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
BIN_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend", "bin")
WANTED = {"bin/ffmpeg.exe": "ffmpeg.exe", "LICENSE.txt": "FFMPEG_LICENSE.txt"}


def download_ffmpeg():
    if all(os.path.exists(os.path.join(BIN_DIR, name)) for name in WANTED.values()):
        print("FFmpeg already exists. Skipping download.")
        return

    print("Downloading FFmpeg (this may take a while)...")
    response = requests.get(FFMPEG_URL, stream=True, timeout=60)
    response.raise_for_status()
    buf = io.BytesIO()
    for chunk in response.iter_content(chunk_size=1 << 20):
        buf.write(chunk)

    print("Extracting FFmpeg...")
    os.makedirs(BIN_DIR, exist_ok=True)
    with zipfile.ZipFile(buf) as z:
        for member in z.namelist():
            for suffix, target in WANTED.items():
                # Archive layout: ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe, .../LICENSE.txt
                if member.endswith("/" + suffix) and member.count("/") == suffix.count("/") + 1:
                    with open(os.path.join(BIN_DIR, target), "wb") as f:
                        f.write(z.read(member))
    missing = [t for t in WANTED.values() if not os.path.exists(os.path.join(BIN_DIR, t))]
    if missing:
        raise RuntimeError(f"FFmpeg archive did not contain: {', '.join(missing)}")
    print(f"FFmpeg downloaded to {BIN_DIR}")


if __name__ == "__main__":
    download_ffmpeg()
