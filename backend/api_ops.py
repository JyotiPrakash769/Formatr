"""API for the operation engine: run tools, "Convert to…" targets, history, presets,
outputs, watched folders, Explorer integration and updates."""
import base64
import json
import os

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel
from starlette.datastructures import UploadFile

from backend import api, graph, jobs, ops, presets, settings
from backend.detect import detect_file, sniff

router = APIRouter()
DESKTOP = lambda: os.environ.get("FORMATR_DESKTOP") == "1"  # noqa: E731


def _err(status, msg, **extra):
    return JSONResponse(status_code=status, content={"error": msg, **extra})


async def _inputs_from(form) -> list:
    """Uploaded files are saved to temp; in the desktop app, original paths can be used directly."""
    inputs = []
    raw_paths = form.get("paths")
    if raw_paths:
        if not DESKTOP():
            raise PermissionError("File paths can only be used from the FORMATR window.")
        for p in json.loads(raw_paths):
            p = os.path.abspath(str(p))
            if not os.path.isfile(p):
                raise FileNotFoundError(f"File not found: {p}")
            inputs.append((p, os.path.basename(p)))
    for key in ("file", "files"):
        for f in form.getlist(key):
            if isinstance(f, UploadFile):
                path = await run_in_threadpool(api.save_upload, f)
                inputs.append((path, os.path.basename(path)))
    return inputs


def _result_json(result: dict) -> dict:
    return {
        "outputs": [{"name": os.path.basename(p), "size": os.path.getsize(p), "path": p if DESKTOP() else None}
                    for p in result["outputs"]],
        "data": result["data"],
    }


@router.get("/ops")
def list_ops():
    return ops.describe()


@router.post("/op/{op_id}")
async def run_operation(op_id: str, request: Request):
    form = await request.form()
    try:
        inputs = await _inputs_from(form)
    except (PermissionError, FileNotFoundError, ValueError) as e:
        return _err(400, str(e))
    params = {k: v for k, v in form.items() if not isinstance(v, UploadFile) and k not in ("paths", "job_id")}
    job_id = form.get("job_id") or None
    source = "path" if form.get("paths") else "upload"
    try:
        result = await run_in_threadpool(ops.run_op, op_id, inputs, params, job_id, None, source)
        return _result_json(result)
    except jobs.Cancelled:
        return _err(499, "Cancelled", cancelled=True)
    except ValueError as e:
        return _err(400, str(e))
    except Exception as e:
        return _err(500, str(e))


class FormatsRequest(BaseModel):
    name: str = ""
    head: str = ""          # base64 of the first bytes (browser files)
    path: str | None = None  # desktop: a real path


@router.post("/formats")
def formats(req: FormatsRequest):
    """What can this file become? Detects the real format, then lists reachable targets."""
    if req.path:
        if not DESKTOP() or not os.path.isfile(req.path):
            return _err(400, "File not available")
        fmt = detect_file(req.path, req.name or os.path.basename(req.path))
    else:
        try:
            head = base64.b64decode(req.head or "")
        except ValueError:
            head = b""
        fmt = sniff(head, req.name)
    return {"format": fmt, "groups": graph.targets_for(fmt)}


@router.get("/output/{name}")
def download_output(name: str):
    path = os.path.join(api.OUTPUT_DIR, os.path.basename(name))
    if not os.path.isfile(path):
        return _err(404, "Not found")
    return FileResponse(path, filename=os.path.basename(path))


class PathRequest(BaseModel):
    path: str
    size: int = 720


@router.post("/preview-path")
def preview_path(req: PathRequest):
    from backend.core import preview
    if not DESKTOP() or not os.path.isfile(req.path) or not preview.can_preview(req.path):
        return _err(404, "No preview")
    try:
        return Response(preview.render_png(req.path, max(64, min(req.size, 1600))), media_type="image/png")
    except Exception as e:
        return _err(500, str(e))


# ---------------------------------------------------------------- history
@router.get("/history")
def history():
    items = ops.load_history()
    for it in items:
        it["can_rerun"] = bool(it["inputs"]) and all(i.get("path") and os.path.isfile(i["path"]) for i in it["inputs"])
        for o in it.get("outputs", []):
            o["exists"] = os.path.isfile(o.get("path") or "")
            if not DESKTOP():
                o["path"] = None
        if not DESKTOP():
            for i in it["inputs"]:
                i["path"] = None
    return items


@router.post("/history/clear")
def history_clear():
    ops.clear_history()
    return {"ok": True}


@router.post("/history/{entry_id}/rerun")
async def history_rerun(entry_id: str):
    entry = next((e for e in ops.load_history() if e["id"] == entry_id), None)
    if not entry:
        return _err(404, "Not found")
    inputs = [(i["path"], i["name"]) for i in entry["inputs"] if i.get("path")]
    if not inputs or len(inputs) != len(entry["inputs"]) or not all(os.path.isfile(p) for p, _ in inputs):
        return _err(400, "The original files are no longer available.")
    try:
        result = await run_in_threadpool(ops.run_op, entry["op"], inputs, entry.get("params") or {}, None, None, "path")
        return _result_json(result)
    except Exception as e:
        return _err(400 if isinstance(e, ValueError) else 500, str(e))


# ---------------------------------------------------------------- presets
class PresetRequest(BaseModel):
    name: str
    op: str
    params: dict = {}


@router.get("/presets")
def list_presets():
    return presets.all_presets()


@router.post("/presets")
def add_preset(req: PresetRequest):
    try:
        return presets.add(req.name, req.op, req.params)
    except ValueError as e:
        return _err(400, str(e))


@router.post("/presets/{preset_id}/delete")
def delete_preset(preset_id: str):
    return {"deleted": presets.remove(preset_id)}


# ---------------------------------------------------------------- watched folders
class WatchRequest(BaseModel):
    folder: str
    preset: str


@router.get("/watches")
def list_watches():
    from backend import watch
    return {"watches": settings.get("watches"), "running": watch.is_running()}


@router.post("/watches")
def add_watch(req: WatchRequest):
    from backend import watch
    try:
        return watch.add(req.folder, req.preset)
    except ValueError as e:
        return _err(400, str(e))


@router.post("/watches/{watch_id}/delete")
def delete_watch(watch_id: str):
    from backend import watch
    return {"deleted": watch.remove(watch_id)}


# ---------------------------------------------------------------- Windows integration
class IntegrationRequest(BaseModel):
    context_menu: bool | None = None
    word_pdf: bool | None = None


@router.get("/integration")
def integration():
    from backend import desktop
    from backend.core import office_convert
    caps = office_convert.capabilities()
    return {
        "context_menu": desktop.context_menu_installed(),
        "context_menu_available": desktop.IS_WINDOWS and desktop.app_exe() is not None,
        "word_pdf": office_convert.word_pdf_prompt_disabled(),
        "word_available": caps["word"],
        "office": caps,
    }


@router.post("/integration")
def set_integration(req: IntegrationRequest):
    from backend import desktop
    from backend.core import office_convert
    try:
        if req.context_menu is not None:
            desktop.set_context_menu(req.context_menu)
        if req.word_pdf is not None:
            office_convert.set_word_pdf_prompt(req.word_pdf)
    except (OSError, ValueError) as e:
        return _err(400, str(e))
    return integration()


# ---------------------------------------------------------------- updates
class UpdateRequest(BaseModel):
    job_id: str | None = None


@router.post("/update/install")
async def update_install(req: UpdateRequest):
    from backend import updater
    if not (DESKTOP() and updater.can_self_update()):
        return _err(400, "Automatic updates work in the installed app. Download the new version from GitHub instead.")
    try:
        await run_in_threadpool(updater.download_and_launch, req.job_id)
        return {"ok": True}
    except jobs.Cancelled:
        return _err(499, "Cancelled", cancelled=True)
    except Exception as e:
        return _err(500, str(e))
