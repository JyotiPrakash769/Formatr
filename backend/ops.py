"""Operation engine: every tool is an operation with an id, run the same way whether it comes
from the UI, a preset, the command line, a watched folder or the Explorer right-click menu.

    run_op("pdf-merge", [("C:/a.pdf", "a.pdf"), ...], {"name": "joined"})

Inputs are file paths; uploads are saved to a temp folder first, while the desktop app can hand
over the user's original paths directly (no copy). Operations write only into their own work
folder; the runner moves results into the output folder, never overwriting an existing file.
"""
import json
import os
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from typing import Callable

from backend import jobs, settings
from backend.detect import detect_file, ext_of

TEMP_ROOT = os.path.join(tempfile.gettempdir(), "formatr_uploads")
ACTIVE: set = set()   # folders in use by running operations (the temp sweep skips them)


@dataclass
class Ctx:
    inputs: list            # [(path, display_name)]
    params: dict
    work: str
    job_id: str | None = None
    zip_name: str | None = None   # name for the ZIP when an operation returns several files

    def p(self, name, default=None):
        value = self.params.get(name)
        return default if value in (None, "") else value

    def progress(self, fraction: float):
        jobs.set_progress(self.job_id, fraction)

    def local(self, i: int = 0, ext: str = None) -> str:
        """A private copy of input i inside the work folder (for converters that write next to
        their input), named after the original, optionally with a corrected extension."""
        path, name = self.inputs[i]
        stem, old = os.path.splitext(name)
        dst = os.path.join(self.work, "in", f"{stem}.{ext}" if ext else name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not os.path.exists(dst):
            shutil.copyfile(path, dst)
        return dst

    def named(self, i: int = 0) -> str:
        """Input i under its display name, copying only if the path doesn't already end with it."""
        path, name = self.inputs[i]
        return path if os.path.basename(path) == name else self.local(i)


@dataclass
class Op:
    id: str
    title: str
    fn: Callable
    multi: bool = False        # all files go into one run (merge, create archive)
    long: bool = False         # FFmpeg/OCR: show real progress, run one at a time


REGISTRY: dict[str, Op] = {}


def op(id: str, title: str, multi: bool = False, long: bool = False):
    def register(fn):
        REGISTRY[id] = Op(id, title, fn, multi, long)
        return fn
    return register


# ---------------------------------------------------------------- history
_history_lock = threading.Lock()
HISTORY_MAX = 200


def _history_path():
    return os.path.join(settings.config_dir(), "history.json")


def load_history() -> list:
    try:
        with open(_history_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _record(entry: dict):
    with _history_lock:
        items = [entry] + load_history()
        tmp = _history_path()
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(items[:HISTORY_MAX], f, indent=1)
        except OSError:
            pass


def clear_history():
    with _history_lock:
        try:
            os.remove(_history_path())
        except OSError:
            pass


# ---------------------------------------------------------------- runner
def _unique(path: str, avoid: set) -> str:
    """Never overwrite: 'photo.jpg' -> 'photo (2).jpg' if taken (or if it's one of the inputs)."""
    if not os.path.exists(path) and os.path.normcase(os.path.abspath(path)) not in avoid:
        return path
    stem, ext = os.path.splitext(path)
    if stem.endswith(".tar"):
        stem, ext = stem[:-4], ".tar" + ext
    n = 2
    while os.path.exists(f"{stem} ({n}){ext}"):
        n += 1
    return f"{stem} ({n}){ext}"


def _deliver(result, ctx: Ctx, out_dir: str) -> list[str]:
    avoid = {os.path.normcase(os.path.abspath(p)) for p, _ in ctx.inputs}
    paths = result if isinstance(result, list) else [result]
    paths = [p for p in paths if p and os.path.exists(p)]
    if not paths:
        raise RuntimeError("The conversion produced no file.")
    if len(paths) > 1:
        name = ctx.zip_name or os.path.splitext(ctx.inputs[0][1])[0] + "_files"
        zpath = os.path.join(ctx.work, name + ".zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            seen = set()
            for p in paths:
                arc = os.path.basename(p)
                while arc in seen:
                    arc = "_" + arc
                seen.add(arc)
                z.write(p, arc)
        paths = [zpath]
    os.makedirs(out_dir, exist_ok=True)
    final = []
    for p in paths:
        dest = _unique(os.path.join(out_dir, os.path.basename(p)), avoid)
        shutil.move(p, dest)
        final.append(dest)
    return final


def run_op(op_id: str, inputs: list, params: dict = None, job_id: str = None, out_dir: str = None,
           source: str = "app") -> dict:
    """Run an operation. inputs: [(path, display_name)]. Returns {"outputs": [paths], "data": ...}."""
    if op_id not in REGISTRY:
        raise ValueError(f"Unknown tool: {op_id}")
    operation = REGISTRY[op_id]
    params = {k: v for k, v in (params or {}).items() if k not in ("job_id", "paths")}
    if not inputs:
        raise ValueError("Choose a file first.")
    for path, _ in inputs:
        if not os.path.isfile(path):
            raise ValueError(f"File not found: {path}")
    if out_dir is None:
        out_dir = settings.get("output_dir")
    os.makedirs(TEMP_ROOT, exist_ok=True)
    work = tempfile.mkdtemp(prefix="op_", dir=TEMP_ROOT)
    in_use = {os.path.normcase(work)} | {os.path.normcase(os.path.dirname(p)) for p, _ in inputs}
    ACTIVE.update(in_use)
    ctx = Ctx(inputs=list(inputs), params=params, work=work, job_id=job_id)
    started = time.time()
    entry = {"id": uuid.uuid4().hex[:12], "time": started, "op": op_id, "title": operation.title, "params": params,
             "inputs": [{"name": n, "path": p if source != "upload" else None} for p, n in inputs], "source": source}
    jobs.start(job_id)
    try:
        result = operation.fn(ctx)
        if isinstance(result, dict):  # data answers (e.g. "Check .env") instead of files
            entry.update(ok=True, outputs=[], seconds=round(time.time() - started, 2))
            _record(entry)
            return {"outputs": [], "data": result}
        outputs = _deliver(result, ctx, out_dir)
        entry.update(ok=True, outputs=[{"name": os.path.basename(p), "path": p, "size": os.path.getsize(p)} for p in outputs],
                     seconds=round(time.time() - started, 2))
        _record(entry)
        return {"outputs": outputs, "data": None}
    except jobs.Cancelled:
        raise
    except Exception as e:
        entry.update(ok=False, error=str(e), outputs=[], seconds=round(time.time() - started, 2))
        _record(entry)
        raise
    finally:
        jobs.finish(job_id)
        ACTIVE.difference_update(in_use)
        shutil.rmtree(work, ignore_errors=True)


def describe() -> list:
    return [{"id": o.id, "title": o.title, "multi": o.multi, "long": o.long} for o in REGISTRY.values()]


def detected_inputs(ctx: Ctx, i: int = 0):
    """(path with an extension matching its real content, detected format)."""
    path, name = ctx.inputs[i]
    fmt = detect_file(path, name)
    if ext_of(name) != fmt and fmt not in ("bin",):
        return ctx.local(i, fmt), fmt
    return ctx.named(i), fmt


# Register all tools
from backend import tool_ops  # noqa: E402,F401
