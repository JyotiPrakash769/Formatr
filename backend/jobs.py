"""Tracks long-running conversions so the UI can show real progress and cancel them.

The front end sends a `job_id` form field with a conversion; long-running processors
(FFmpeg) report progress here, and /api/progress and /api/cancel read and act on it.
"""
import threading
import time

_jobs: dict = {}
_lock = threading.Lock()


class Cancelled(Exception):
    """Raised inside a conversion when the user cancelled it."""


def start(job_id: str | None):
    if not job_id:
        return
    with _lock:
        _cleanup()
        _jobs[job_id] = {"progress": None, "cancelled": False, "proc": None, "updated": time.time()}


def set_progress(job_id: str | None, fraction: float):
    if not job_id:
        return
    with _lock:
        job = _jobs.get(job_id)
        if job:
            job["progress"] = max(0.0, min(1.0, fraction))
            job["updated"] = time.time()


def attach_process(job_id: str | None, proc):
    """Remember the subprocess so a cancel can stop it."""
    if not job_id:
        return
    with _lock:
        job = _jobs.get(job_id)
        if job:
            job["proc"] = proc
            if job["cancelled"]:
                proc.kill()


def is_cancelled(job_id: str | None) -> bool:
    with _lock:
        job = _jobs.get(job_id) if job_id else None
        return bool(job and job["cancelled"])


def cancel(job_id: str) -> bool:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            # The request may not have reached the server yet: remember the cancel
            _jobs[job_id] = {"progress": None, "cancelled": True, "proc": None, "updated": time.time()}
            return False
        job["cancelled"] = True
        proc = job["proc"]
    if proc is not None and proc.poll() is None:
        proc.kill()
    return True


def get(job_id: str) -> dict:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return {"known": False, "progress": None, "cancelled": False}
        return {"known": True, "progress": job["progress"], "cancelled": job["cancelled"]}


def finish(job_id: str | None):
    if not job_id:
        return
    with _lock:
        _jobs.pop(job_id, None)


def _cleanup():
    cutoff = time.time() - 3600
    for key in [k for k, v in _jobs.items() if v["updated"] < cutoff]:
        _jobs.pop(key, None)
