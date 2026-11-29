"""User settings for FORMATR, stored as JSON in the user's app-data folder."""
import json
import os
import threading

_DEFAULTS = {
    "output_dir": os.path.join(os.path.expanduser("~"), "Downloads", "FORMATR_Output"),
    "check_updates": True,
    "anthropic_api_key": "",
    "watches": [],          # [{"id", "folder", "preset"}] watched folders
}
_lock = threading.Lock()


def config_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, "FORMATR")
    os.makedirs(path, exist_ok=True)
    return path


def _config_path() -> str:
    return os.path.join(config_dir(), "config.json")


def load() -> dict:
    with _lock:
        data = dict(_DEFAULTS)
        try:
            with open(_config_path(), "r", encoding="utf-8") as f:
                saved = json.load(f)
            data.update({k: v for k, v in saved.items() if k in _DEFAULTS})
        except (OSError, ValueError):
            pass
        return data


def save(changes: dict) -> dict:
    data = load()
    data.update({k: v for k, v in changes.items() if k in _DEFAULTS})
    with _lock:
        path = _config_path()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        try:
            os.replace(tmp, path)  # atomic when the folder allows it
        except OSError:
            # Redirected/synced AppData folders can refuse renames; write in place instead
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            try:
                os.remove(tmp)
            except OSError:
                pass
    return data


def get(key: str):
    return load()[key]
