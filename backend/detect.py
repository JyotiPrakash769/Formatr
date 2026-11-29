"""Work out a file's real format from its first bytes, falling back to the extension.

Catches files whose extension lies (a ".jpg" that is really WebP) or is missing.
"""
import os
import zipfile

# Extensions we treat as the same format
ALIASES = {"jpeg": "jpg", "jpe": "jpg", "tif": "tiff", "htm": "html", "yml": "yaml", "markdown": "md",
           "heif": "heic", "tgz": "tar.gz", "mpeg": "mpg", "oga": "ogg", "m4v": "mp4"}

# Camera RAW formats are TIFF-like containers; the extension tells them apart
RAW_EXT = {"cr2", "cr3", "nef", "arw", "dng", "orf", "rw2", "raf", "pef", "srw"}


def normalize_ext(ext: str) -> str:
    ext = (ext or "").lower().lstrip(".")
    return ALIASES.get(ext, ext)


def ext_of(name: str) -> str:
    name = (name or "").lower()
    for double in ("tar.gz", "tar.bz2", "tar.xz"):
        if name.endswith("." + double):
            return double
    return normalize_ext(os.path.splitext(name)[1])


def _ftyp(head: bytes):
    if len(head) >= 12 and head[4:8] == b"ftyp":
        brand = head[8:12].decode("latin-1").strip().lower()
        if brand in ("heic", "heix", "hevc", "heim", "heis", "mif1", "msf1"):
            return "heic"
        if brand in ("avif", "avis"):
            return "avif"
        if brand == "qt":
            return "mov"
        if brand in ("m4a", "m4b", "m4p"):
            return "m4a"
        if brand == "crx":
            return "cr3"
        return "mp4"
    return None


def _zip_kind(path: str):
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "mimetype" in names:
                mt = z.read("mimetype").decode("ascii", "ignore").strip()
                return {"application/epub+zip": "epub",
                        "application/vnd.oasis.opendocument.text": "odt",
                        "application/vnd.oasis.opendocument.spreadsheet": "ods",
                        "application/vnd.oasis.opendocument.presentation": "odp"}.get(mt, "zip")
            if "[Content_Types].xml" in names:
                if any(n.startswith("word/") for n in names):
                    return "docx"
                if any(n.startswith("xl/") for n in names):
                    return "xlsx"
                if any(n.startswith("ppt/") for n in names):
                    return "pptx"
            if names and all(os.path.splitext(n)[1].lower() in (".jpg", ".jpeg", ".png", ".gif", ".webp", "") for n in names):
                return "cbz"
    except (zipfile.BadZipFile, OSError, KeyError):
        pass
    return "zip"


def sniff(head: bytes, name: str = "", path: str = None) -> str:
    """Best guess of the format. `head` should be the first few KB of the file."""
    by_name = ext_of(name)
    if by_name in RAW_EXT:
        return by_name
    h = head or b""
    checks = [
        (h.startswith(b"\x89PNG\r\n\x1a\n"), "png"),
        (h.startswith(b"\xff\xd8\xff"), "jpg"),
        (h[:6] in (b"GIF87a", b"GIF89a"), "gif"),
        (h[:4] == b"RIFF" and h[8:12] == b"WEBP", "webp"),
        (h[:4] == b"RIFF" and h[8:12] == b"WAVE", "wav"),
        (h[:4] == b"RIFF" and h[8:12] == b"AVI ", "avi"),
        (h.startswith(b"BM") and len(h) > 14, "bmp"),
        (h[:4] in (b"II*\x00", b"MM\x00*"), "tiff"),
        (h[:4] == b"\x00\x00\x01\x00", "ico"),
        (h.startswith(b"8BPS"), "psd"),
        (h.startswith(b"%PDF"), "pdf"),
        (h.startswith(b"7z\xbc\xaf\x27\x1c"), "7z"),
        (h.startswith(b"Rar!\x1a\x07"), "rar"),
        (h.startswith(b"\x1f\x8b"), "tar.gz" if by_name in ("tar.gz", "") else "gz"),
        (h.startswith(b"BZh"), "tar.bz2" if by_name == "tar.bz2" else "bz2"),
        (h.startswith(b"\xfd7zXZ\x00"), "tar.xz" if by_name == "tar.xz" else "xz"),
        (h.startswith(b"SQLite format 3\x00"), "sqlite"),
        (h.startswith(b"{\\rtf"), "rtf"),
        (h.startswith(b"fLaC"), "flac"),
        (h.startswith(b"OggS"), "ogg"),
        (h.startswith(b"ID3") or (len(h) > 1 and h[0] == 0xFF and (h[1] & 0xE0) == 0xE0 and by_name != "aac"), "mp3"),
        (h.startswith(b"\x1aE\xdf\xa3"), "webm" if by_name == "webm" else "mkv"),
        (h.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"), by_name if by_name in ("doc", "xls", "ppt", "msg") else "doc"),
        (len(h) > 68 and h[60:68] == b"BOOKMOBI", "mobi"),
    ]
    for ok, fmt in checks:
        if ok:
            return fmt
    ftyp = _ftyp(h)
    if ftyp:
        return ftyp
    if h.startswith(b"PK\x03\x04"):
        if by_name in ("docx", "xlsx", "pptx", "epub", "odt", "ods", "odp", "cbz", "jar", "apk"):
            return by_name
        return _zip_kind(path) if path else "zip"
    if len(h) > 262 and h[257:262] == b"ustar":
        return "tar"
    # Text formats: trust a text-like extension, otherwise look at the content
    text = h[:2048].decode("utf-8", "ignore").lstrip("﻿ \t\r\n").lower()
    if by_name:
        return by_name
    if text.startswith("<svg") or ("<svg" in text[:300] and text.startswith("<?xml")):
        return "svg"
    if text.startswith("<!doctype html") or text.startswith("<html"):
        return "html"
    if text.startswith("<?xml"):
        return "xml"
    if text.startswith("{") or text.startswith("["):
        return "json"
    if text.startswith("webvtt"):
        return "vtt"
    return by_name or "bin"


def detect_file(path: str, name: str = None) -> str:
    try:
        with open(path, "rb") as f:
            head = f.read(4096)
    except OSError:
        head = b""
    return sniff(head, name or os.path.basename(path), path)
