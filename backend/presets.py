"""Presets: a tool plus saved settings, e.g. "Video for WhatsApp" = video-compress at 16 MB.

Built-in presets ship with the app; user presets live in %APPDATA%\\FORMATR\\presets.json.
The same presets drive the tool cards, the command line, watched folders and the Explorer
right-click menu.
"""
import json
import os
import re
import threading

from backend import settings

BUILTIN = [
    {"id": "email-photo", "name": "Photo for email (under 1 MB)", "op": "img-compress", "params": {"size_kb": "1000"},
     "kind": "image"},
    {"id": "web-image", "name": "Web image (WEBP)", "op": "img-convert", "params": {"target_format": "WEBP"}, "kind": "image"},
    {"id": "to-jpg", "name": "Convert to JPG", "op": "convert", "params": {"target": "jpg"}, "kind": "image"},
    {"id": "to-png", "name": "Convert to PNG", "op": "convert", "params": {"target": "png"}, "kind": "image"},
    {"id": "to-pdf", "name": "Convert to PDF", "op": "convert", "params": {"target": "pdf"}, "kind": "any"},
    {"id": "clean-photo", "name": "Remove location & camera data", "op": "img-strip", "params": {}, "kind": "image"},
    {"id": "whatsapp-video", "name": "Video for WhatsApp (under 16 MB)", "op": "video-compress", "params": {"target_mb": "16"},
     "kind": "video"},
    {"id": "discord-video", "name": "Video for Discord (under 10 MB)", "op": "video-compress", "params": {"target_mb": "10"},
     "kind": "video"},
    {"id": "email-video", "name": "Video for email (under 25 MB)", "op": "video-compress", "params": {"target_mb": "25"},
     "kind": "video"},
    {"id": "mp3", "name": "Audio as MP3", "op": "convert", "params": {"target": "mp3"}, "kind": "media"},
    {"id": "small-pdf", "name": "Smallest PDF", "op": "pdf-compress", "params": {"level": "high"}, "kind": "pdf"},
    {"id": "searchable-pdf", "name": "Searchable PDF (OCR)", "op": "ocr", "params": {"output": "pdf"}, "kind": "document"},
]
for p in BUILTIN:
    p["builtin"] = True

_lock = threading.Lock()


def _path():
    return os.path.join(settings.config_dir(), "presets.json")


def _load_user() -> list:
    try:
        with open(_path(), encoding="utf-8") as f:
            return [p for p in json.load(f) if isinstance(p, dict) and p.get("id") and p.get("op")]
    except (OSError, ValueError):
        return []


def _save_user(items: list):
    with open(_path(), "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)


def all_presets() -> list:
    return BUILTIN + [dict(p, builtin=False) for p in _load_user()]


def get(preset_id: str) -> dict | None:
    return next((p for p in all_presets() if p["id"] == preset_id), None)


def add(name: str, op: str, params: dict) -> dict:
    from backend.ops import REGISTRY
    name = (name or "").strip()
    if not name:
        raise ValueError("Give the preset a name.")
    if op not in REGISTRY:
        raise ValueError(f"Unknown tool: {op}")
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "preset"
    with _lock:
        items = _load_user()
        taken = {p["id"] for p in all_presets()}
        pid, n = base, 2
        while pid in taken:
            pid, n = f"{base}-{n}", n + 1
        preset = {"id": pid, "name": name, "op": op, "kind": "any",
                  "params": {k: str(v) for k, v in (params or {}).items() if k not in ("job_id", "paths")}}
        items.append(preset)
        _save_user(items)
    return dict(preset, builtin=False)


def remove(preset_id: str) -> bool:
    with _lock:
        items = _load_user()
        keep = [p for p in items if p["id"] != preset_id]
        if len(keep) == len(items):
            return False
        _save_user(keep)
        return True
