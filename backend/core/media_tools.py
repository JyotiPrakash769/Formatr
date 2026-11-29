"""Video and audio editing with FFmpeg: compress to a size, trim, resize, mute, frames,
normalise volume, change bitrate, remove silence. All report progress and can be cancelled."""
import os
import re
import subprocess
import sys

from backend.core.av_processor import AVProcessor, run_ffmpeg

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def parse_time(value) -> float | None:
    """'83', '1:23', '00:01:23.5' -> seconds. Empty -> None."""
    value = str(value or "").strip()
    if not value:
        return None
    if not re.fullmatch(r"\d+(:\d{1,2}){0,2}(\.\d+)?", value):
        raise ValueError(f"“{value}” isn't a time. Use seconds or mm:ss, e.g. 1:30.")
    seconds = 0.0
    for part in value.split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def probe(path: str) -> dict:
    """Duration (s), whether there's video/audio, and the video height, from ffmpeg's banner."""
    AVProcessor.check_ffmpeg()
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", path], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", creationflags=_NO_WINDOW).stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", out)
    duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None
    video = re.search(r"Stream #.*Video:.*?(\d{2,5})x(\d{2,5})", out)
    return {
        "duration": duration,
        "has_video": bool(video),
        "has_audio": "Audio:" in out,
        "width": int(video.group(1)) if video else None,
        "height": int(video.group(2)) if video else None,
    }


def _out(work: str, src: str, suffix: str, ext: str = None) -> str:
    stem, src_ext = os.path.splitext(os.path.basename(src))
    return os.path.join(work, f"{stem}{suffix}{ext or src_ext}")


# ---------------------------------------------------------------- video
def compress_video_to_size(src: str, work: str, target_mb: float, job_id=None) -> str:
    """Two-pass H.264 encode aimed at just under target_mb (MB = 1,000,000 bytes, as apps count)."""
    info = probe(src)
    if not info["duration"]:
        raise ValueError("Couldn't read the video's length.")
    if target_mb <= 0:
        raise ValueError("Choose a size above 0 MB.")
    total_kbps = target_mb * 8000 * 0.95 / info["duration"]          # 5% container overhead
    audio_kbps = 0 if not info["has_audio"] else (64 if total_kbps < 400 else 96 if total_kbps < 1000 else 128)
    video_kbps = int(total_kbps - audio_kbps)
    if video_kbps < 50:
        raise ValueError(f"{target_mb:g} MB is too small for a {info['duration']:.0f}-second video. Try a larger size or trim it first.")
    # Lower the resolution when the bitrate can't carry it
    filters = []
    h = info["height"] or 0
    for limit, max_h in ((300, 360), (700, 480), (1500, 720), (3500, 1080)):
        if video_kbps < limit and h > max_h:
            filters = ["-vf", f"scale=-2:{max_h}"]
            break
    out = _out(work, src, "_compressed", ".mp4")
    passlog = os.path.join(work, "ffmpeg2pass")
    common = ["-c:v", "libx264", "-preset", "medium", "-b:v", f"{video_kbps}k", *filters, "-passlogfile:v", passlog]
    run_ffmpeg(["-i", src, *common, "-pass:v", "1", "-an", "-f", "null", os.devnull], job_id, passes=(0.0, 0.45))
    audio = ["-c:a", "aac", "-b:a", f"{audio_kbps}k"] if audio_kbps else ["-an"]
    run_ffmpeg(["-i", src, *common, "-pass:v", "2", *audio, "-movflags", "+faststart", out], job_id, passes=(0.45, 1.0))
    return out


def trim(src: str, work: str, start, end, precise: bool = True, job_id=None) -> str:
    s, e = parse_time(start), parse_time(end)
    if s is None and e is None:
        raise ValueError("Enter a start or end time.")
    if s is not None and e is not None and e <= s:
        raise ValueError("The end time must be after the start time.")
    out = _out(work, src, "_trimmed")
    cut = (["-ss", str(s)] if s else []) + (["-to", str(e)] if e is not None else [])
    if precise:
        run_ffmpeg(["-i", src, *cut, out], job_id)                          # re-encode: frame-accurate
    else:
        run_ffmpeg([*cut, "-i", src, "-c", "copy", "-avoid_negative_ts", "make_zero", out], job_id)  # instant
    return out


def resize_video(src: str, work: str, height: int, job_id=None) -> str:
    out = _out(work, src, f"_{height}p", ".mp4")
    run_ffmpeg(["-i", src, "-vf", f"scale=-2:{int(height)}", "-c:v", "libx264", "-crf", "23", "-preset", "medium",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out], job_id)
    return out


def mute(src: str, work: str, job_id=None) -> str:
    out = _out(work, src, "_muted")
    run_ffmpeg(["-i", src, "-an", "-c:v", "copy", out], job_id)
    return out


def extract_frames(src: str, work: str, every_seconds: float, fmt: str = "jpg", job_id=None) -> list[str]:
    frames = os.path.join(work, "frames")
    os.makedirs(frames, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    pattern = os.path.join(frames, f"{stem}_%04d.{fmt}")
    rate = f"fps=1/{max(0.04, float(every_seconds))}"
    run_ffmpeg(["-i", src, "-vf", rate, *(["-q:v", "2"] if fmt == "jpg" else []), pattern], job_id)
    out = sorted(os.path.join(frames, f) for f in os.listdir(frames))
    if not out:
        raise ValueError("No frames were extracted.")
    return out


def gif_to_mp4(src: str, work: str, job_id=None) -> str:
    out = _out(work, src, "", ".mp4")
    run_ffmpeg(["-i", src, "-movflags", "+faststart", "-pix_fmt", "yuv420p", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", out], job_id)
    return out


# ---------------------------------------------------------------- audio
def audio_trim(src: str, work: str, start, end, job_id=None) -> str:
    return trim(src, work, start, end, precise=True, job_id=job_id)


def normalize(src: str, work: str, job_id=None) -> str:
    """EBU R128 loudness normalisation to -16 LUFS (streaming/podcast level)."""
    out = _out(work, src, "_normalized")
    video = ["-c:v", "copy"] if probe(src)["has_video"] else []
    run_ffmpeg(["-i", src, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", *video, out], job_id)
    return out


def change_bitrate(src: str, work: str, kbps: int, job_id=None) -> str:
    out = _out(work, src, f"_{int(kbps)}k", ".mp3")
    run_ffmpeg(["-i", src, "-vn", "-c:a", "libmp3lame", "-b:a", f"{int(kbps)}k", out], job_id)
    return out


def remove_silence(src: str, work: str, threshold_db: int = -45, min_silence: float = 0.6, job_id=None) -> str:
    out = _out(work, src, "_trimmed_silence")
    t = f"{int(threshold_db)}dB"
    af = (f"silenceremove=start_periods=1:start_silence=0.2:start_threshold={t}:"
          f"stop_periods=-1:stop_duration={float(min_silence)}:stop_threshold={t}")
    run_ffmpeg(["-i", src, "-vn", "-af", af, out], job_id)
    return out
