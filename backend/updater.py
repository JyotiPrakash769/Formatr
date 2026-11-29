"""One-click updates for the installed app: download the latest installer from GitHub releases,
check its SHA-256 when GitHub publishes one, and run it (it closes FORMATR, upgrades, reopens)."""
import hashlib
import os
import subprocess
import sys
import tempfile

import requests

from backend import jobs

REPO = "JyotiPrakash769/Formatr"
API = f"https://api.github.com/repos/{REPO}/releases/latest"


def can_self_update() -> bool:
    """Only an installed copy updates itself (a portable ZIP copy should be re-downloaded)."""
    if not getattr(sys, "frozen", False) or sys.platform != "win32":
        return False
    exe_dir = os.path.normcase(os.path.dirname(sys.executable))
    return os.path.exists(os.path.join(exe_dir, "unins000.exe"))  # created by the Inno Setup installer


def latest_installer() -> dict:
    rel = requests.get(API, headers={"Accept": "application/vnd.github+json"}, timeout=20).json()
    asset = next((a for a in rel.get("assets", []) if a["name"].lower().startswith("formatr_setup") and a["name"].endswith(".exe")), None)
    if not asset:
        raise RuntimeError("The latest release has no installer to download.")
    if not asset["browser_download_url"].startswith(f"https://github.com/{REPO}/releases/download/"):
        raise RuntimeError("Unexpected download location; not installing.")
    return {"tag": rel.get("tag_name"), "name": asset["name"], "url": asset["browser_download_url"],
            "size": asset.get("size"), "digest": asset.get("digest")}


def download_and_launch(job_id: str = None):
    info = latest_installer()
    jobs.start(job_id)
    try:
        path = os.path.join(tempfile.gettempdir(), info["name"])
        sha = hashlib.sha256()
        with requests.get(info["url"], stream=True, timeout=60) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length") or info.get("size") or 0)
            done = 0
            with open(path, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    if jobs.is_cancelled(job_id):
                        raise jobs.Cancelled()
                    f.write(chunk)
                    sha.update(chunk)
                    done += len(chunk)
                    if total:
                        jobs.set_progress(job_id, done / total)
        digest = (info.get("digest") or "").lower()
        if digest.startswith("sha256:") and digest.split(":", 1)[1] != sha.hexdigest():
            os.remove(path)
            raise RuntimeError("The download didn't match GitHub's checksum, so it wasn't installed.")
        # The installer closes FORMATR (Restart Manager), upgrades in place and starts it again
        subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS", "/NORESTART"],
                         close_fds=True)
    finally:
        jobs.finish(job_id)
