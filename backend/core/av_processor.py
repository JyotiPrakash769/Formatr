import os
import re
import sys
import subprocess
import shutil
import threading

from backend import jobs

def _use_bundled_ffmpeg():
    """Put a bundled backend/bin/ffmpeg.exe first on PATH so every "ffmpeg" call finds it.
    Covers the packaged app (PyInstaller's _MEIPASS) and running from source."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), "backend", "bin"))
    candidates.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin"))
    for bin_dir in candidates:
        if os.path.isfile(os.path.join(bin_dir, "ffmpeg.exe")) or os.path.isfile(os.path.join(bin_dir, "ffmpeg")):
            os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
            return

_use_bundled_ffmpeg()

# Don't flash a console window for every FFmpeg run in the windowed app
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")


def run_ffmpeg(args: list, job_id: str = None, passes: tuple = (0.0, 1.0)):
    """Run ffmpeg with the given arguments (without the leading "ffmpeg").

    Reports progress to `jobs` scaled into the `passes` range (so a two-pass job can
    report 0-50% then 50-100%), and stops early if the job is cancelled.
    """
    if jobs.is_cancelled(job_id):
        raise jobs.Cancelled()
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-y", *args[:-1], "-progress", "pipe:1", "-nostats", args[-1]]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace", creationflags=_NO_WINDOW) as proc:
        _watch_ffmpeg(proc, job_id, passes)

    if jobs.is_cancelled(job_id):
        raise jobs.Cancelled()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {proc.formatr_stderr_tail}")
    jobs.set_progress(job_id, passes[1])


def _watch_ffmpeg(proc, job_id, passes):
    """Read FFmpeg's progress output until it exits (pipes are closed by the caller's `with`)."""
    jobs.attach_process(job_id, proc)

    stderr_lines = []
    duration = {"s": None}

    def read_stderr():
        for line in proc.stderr:
            stderr_lines.append(line)
            if duration["s"] is None:
                m = _DURATION_RE.search(line)
                if m:
                    h, mi, s = m.groups()
                    duration["s"] = int(h) * 3600 + int(mi) * 60 + float(s)

    reader = threading.Thread(target=read_stderr, daemon=True)
    reader.start()

    start, end = passes
    for line in proc.stdout:
        key, _, value = line.strip().partition("=")
        if key in ("out_time_us", "out_time_ms") and duration["s"]:
            try:
                done = int(value) / 1_000_000
            except ValueError:
                continue
            jobs.set_progress(job_id, start + (end - start) * min(1.0, done / duration["s"]))
    proc.wait()
    reader.join(timeout=5)
    proc.formatr_stderr_tail = "".join(stderr_lines[-15:]).strip()


class AVProcessor:
    @staticmethod
    def check_ffmpeg():
        if not shutil.which("ffmpeg"):
            raise EnvironmentError("FFmpeg not found. Run utils/download_ffmpeg.py or install FFmpeg.")

    @staticmethod
    def convert_media(file_path: str, target_format: str, output_dir: str = None, job_id: str = None) -> str:
        """
        Convert audio or video to target format using FFmpeg.
        """
        AVProcessor.check_ffmpeg()
        name_no_ext = os.path.splitext(os.path.basename(file_path))[0]
        output_path = os.path.join(output_dir, f"{name_no_ext}.{target_format}")
        try:
            run_ffmpeg(["-i", file_path, output_path], job_id)
        except Exception:
            if os.path.exists(output_path):
                os.remove(output_path)  # don't leave a half-written file behind
            raise
        return output_path

    @staticmethod
    def compress_video(file_path: str, target_res: str = None, bitrate: str = None, job_id: str = None) -> str:
        """
        Compress video by changing resolution or bitrate.
        target_res: e.g. "1280x720" or "-1:720"
        bitrate: e.g. "1M", "500k"
        """
        AVProcessor.check_ffmpeg()
        base, ext = os.path.splitext(file_path)
        output_path = f"{base}_compressed{ext}"
        args = ["-i", file_path]
        if target_res:
            args += ["-vf", f"scale={target_res}"]
        if bitrate:
            args += ["-b:v", bitrate]
        run_ffmpeg(args + [output_path], job_id)
        return output_path

    @staticmethod
    def video_to_gif(file_path: str, output_dir: str, fps: int = 10, width: int = 480, job_id: str = None) -> str:
        """
        Convert video to optimized GIF with palette generation.
        fps: frames per second (lower = smaller file)
        width: output width in pixels (height auto-scaled)
        """
        AVProcessor.check_ffmpeg()
        name_no_ext = os.path.splitext(os.path.basename(file_path))[0]
        output_path = os.path.join(output_dir, f"{name_no_ext}.gif")
        palette_path = os.path.join(os.path.dirname(file_path), f"{name_no_ext}_palette.png")
        try:
            # Pass 1: build an optimised palette; pass 2: render the GIF with it
            run_ffmpeg(["-i", file_path, "-vf", f"fps={fps},scale={width}:-1:flags=lanczos,palettegen", palette_path],
                       job_id, passes=(0.0, 0.3))
            run_ffmpeg(["-i", file_path, "-i", palette_path,
                        "-lavfi", f"fps={fps},scale={width}:-1:flags=lanczos[x];[x][1:v]paletteuse", output_path],
                       job_id, passes=(0.3, 1.0))
            return output_path
        except Exception:
            if os.path.exists(output_path):
                os.remove(output_path)
            raise
        finally:
            if os.path.exists(palette_path):
                os.remove(palette_path)
