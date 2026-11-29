"""Watched folders: while FORMATR is open, new files that land in a watched folder are converted
with the chosen preset (e.g. iPhone HEIC photos -> JPG). Results go to the output folder."""
import os
import threading
import time
import uuid

from backend import settings

POLL_SECONDS = 3
SKIP_EXT = {".tmp", ".crdownload", ".part", ".partial", ".download", ".opdownload", ".!ut"}

_thread = None
_stop = threading.Event()
_seen: dict[str, dict] = {}       # watch id -> {path: (size, mtime)} already handled or pre-existing
_pending: dict[str, tuple] = {}   # path -> (size, first seen) waiting for the file to stop growing
_on_done = None                   # callback(list of (watch, input, outputs or error))


def _files(folder):
    try:
        with os.scandir(folder) as it:
            return {e.path: (e.stat().st_size, e.stat().st_mtime) for e in it
                    if e.is_file() and not e.name.startswith(("~$", ".")) and os.path.splitext(e.name)[1].lower() not in SKIP_EXT}
    except OSError:
        return {}


def _loop():
    from backend import ops, presets
    while not _stop.wait(POLL_SECONDS):
        done = []
        for w in settings.get("watches"):
            folder, wid = w.get("folder"), w.get("id")
            if not folder or not os.path.isdir(folder):
                continue
            current = _files(folder)
            if wid not in _seen:
                _seen[wid] = dict(current)   # files already there when watching starts are left alone
                continue
            for path, (size, mtime) in current.items():
                if _seen[wid].get(path) == (size, mtime):
                    continue
                prev = _pending.get(path)
                if not prev or prev[0] != size:
                    _pending[path] = (size, time.time())   # still being written? check again next round
                    continue
                _pending.pop(path, None)
                _seen[wid][path] = (size, mtime)
                preset = presets.get(w.get("preset", ""))
                if not preset:
                    continue
                try:
                    result = ops.run_op(preset["op"], [(path, os.path.basename(path))], preset.get("params", {}),
                                        source="watch")
                    done.append((w, path, result["outputs"], None))
                except Exception as e:
                    done.append((w, path, [], str(e)))
        if done and _on_done:
            try:
                _on_done(done)
            except Exception:
                pass


def start(on_done=None):
    global _thread, _on_done
    _on_done = on_done or _on_done
    if _thread and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="formatr-watch", daemon=True)
    _thread.start()


def stop():
    _stop.set()


def is_running() -> bool:
    return bool(_thread and _thread.is_alive())


def add(folder: str, preset_id: str) -> dict:
    from backend import presets
    folder = os.path.abspath(os.path.expanduser((folder or "").strip()))
    if not os.path.isdir(folder):
        raise ValueError("That folder doesn't exist.")
    if not presets.get(preset_id):
        raise ValueError("Choose what to do with new files.")
    from backend import api
    if os.path.normcase(folder) == os.path.normcase(os.path.abspath(api.OUTPUT_DIR)):
        raise ValueError("Don't watch the output folder itself: FORMATR would convert its own results forever.")
    watches = settings.get("watches")
    if any(os.path.normcase(w["folder"]) == os.path.normcase(folder) for w in watches):
        raise ValueError("That folder is already being watched.")
    entry = {"id": uuid.uuid4().hex[:8], "folder": folder, "preset": preset_id}
    settings.save({"watches": watches + [entry]})
    return entry


def remove(watch_id: str) -> bool:
    watches = settings.get("watches")
    keep = [w for w in watches if w.get("id") != watch_id]
    settings.save({"watches": keep})
    _seen.pop(watch_id, None)
    return len(keep) != len(watches)
