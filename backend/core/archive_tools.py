"""Create archives (ZIP / 7z / TAR.GZ, optionally password-protected) and extract almost any
archive (ZIP, 7z, RAR, TAR, GZ, BZ2, XZ) into a ZIP that opens anywhere."""
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile

import py7zr
import pyzipper

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _unique_names(paths):
    seen = {}
    for p in paths:
        name = os.path.basename(p)
        stem, ext = os.path.splitext(name)
        n = seen.get(name, 0)
        seen[name] = n + 1
        yield p, name if n == 0 else f"{stem} ({n}){ext}"


def create(paths: list[str], work: str, fmt: str = "zip", password: str = "", name: str = "") -> str:
    if not paths:
        raise ValueError("Choose files to put in the archive.")
    name = (name or os.path.splitext(os.path.basename(paths[0]))[0] + ("" if len(paths) == 1 else "_and_more")).strip()
    if fmt == "zip":
        out = os.path.join(work, f"{name}.zip")
        if password:
            with pyzipper.AESZipFile(out, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as z:
                z.setpassword(password.encode("utf-8"))
                for p, arc in _unique_names(paths):
                    z.write(p, arc)
        else:
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for p, arc in _unique_names(paths):
                    z.write(p, arc)
    elif fmt == "7z":
        out = os.path.join(work, f"{name}.7z")
        with py7zr.SevenZipFile(out, "w", password=password or None,
                                header_encryption=bool(password)) as z:
            for p, arc in _unique_names(paths):
                z.write(p, arc)
    elif fmt in ("tar.gz", "gztar"):
        if password:
            raise ValueError("TAR.GZ can't have a password. Choose ZIP or 7z.")
        out = os.path.join(work, f"{name}.tar.gz")
        with tarfile.open(out, "w:gz") as t:
            for p, arc in _unique_names(paths):
                t.add(p, arc)
    else:
        raise ValueError(f"Unsupported archive type: {fmt}")
    return out


def _safe_members_dir(root: str):
    """Guard against archives that try to write outside the extraction folder."""
    root = os.path.realpath(root)
    for folder, _, files in os.walk(root):
        for f in files:
            if not os.path.realpath(os.path.join(folder, f)).startswith(root):
                raise ValueError("This archive contains unsafe paths.")


def extract(src: str, work: str, password: str = "") -> str:
    """Extract into a folder, then return a ZIP of the contents (or the single file inside)."""
    dest = os.path.join(work, "extracted")
    os.makedirs(dest, exist_ok=True)
    from backend.detect import detect_file
    kind = detect_file(src)
    pw = password or None
    try:
        if kind in ("zip", "docx", "xlsx", "pptx", "epub", "cbz", "odt", "ods", "odp"):
            with pyzipper.AESZipFile(src) as z:
                if pw:
                    z.setpassword(pw.encode("utf-8"))
                for member in z.namelist():
                    target = os.path.realpath(os.path.join(dest, member))
                    if not target.startswith(os.path.realpath(dest)):
                        raise ValueError("This archive contains unsafe paths.")
                z.extractall(dest)
        elif kind == "7z":
            with py7zr.SevenZipFile(src, "r", password=pw) as z:
                z.extractall(dest)
        elif kind in ("tar", "tar.gz", "tar.bz2", "tar.xz", "gz", "bz2", "xz"):
            if kind in ("gz", "bz2", "xz") and not tarfile.is_tarfile(src):
                import bz2, gzip, lzma
                opener = {"gz": gzip.open, "bz2": bz2.open, "xz": lzma.open}[kind]
                inner = os.path.join(dest, os.path.splitext(os.path.basename(src))[0])
                with opener(src, "rb") as fin, open(inner, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
            else:
                with tarfile.open(src) as t:
                    t.extractall(dest, filter="data")
        elif kind == "rar":
            # Windows 10+ ships bsdtar (libarchive), which reads RAR and RAR5
            tar = shutil.which("tar") if sys.platform != "win32" else os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")
            if not tar or not os.path.exists(tar):
                raise EnvironmentError("Extracting RAR needs Windows 10 or later.")
            if pw:
                raise ValueError("Password-protected RAR files aren't supported yet.")
            r = subprocess.run([tar, "-xf", src, "-C", dest], capture_output=True, text=True, creationflags=_NO_WINDOW)
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip() or "Couldn't extract this RAR file.")
        else:
            raise ValueError("This doesn't look like an archive FORMATR can open.")
    except (RuntimeError, py7zr.exceptions.PasswordRequired) as e:
        msg = str(e).lower()
        if "password" in msg or "encrypted" in msg or isinstance(e, py7zr.exceptions.PasswordRequired):
            raise ValueError("This archive is password-protected. Enter the password and try again.")
        raise
    _safe_members_dir(dest)

    files = [os.path.join(f, n) for f, _, ns in os.walk(dest) for n in ns]
    if not files:
        raise ValueError("The archive is empty.")
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0].removesuffix(".tar") + ".zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, os.path.relpath(f, dest))
    return out
