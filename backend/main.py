from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from urllib.parse import urlsplit
import os
import sys

VERSION = "2.3.0"
app = FastAPI(title="FORMATR", version=VERSION)

# The API only serves FORMATR's own window. Websites open in the user's browser must not
# be able to drive it (it reads and writes files), so:
#  - Host must be the loopback address (blocks DNS-rebinding tricks),
#  - a cross-site Origin is refused,
#  - state-changing API calls need a custom header, which plain cross-site forms can't send.
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
API_HEADER = "x-formatr"

def _hostname(host_header: str) -> str:
    """'127.0.0.1:5000' -> '127.0.0.1', '[::1]:5000' -> '[::1]'."""
    if host_header.startswith("["):
        return host_header.split("]")[0] + "]"
    return host_header.rsplit(":", 1)[0]

@app.middleware("http")
async def local_only(request: Request, call_next):
    if _hostname(request.headers.get("host") or "") not in ALLOWED_HOSTS:
        return JSONResponse(status_code=403, content={"error": "Forbidden host"})
    origin = request.headers.get("origin")
    if origin and origin != "null" and urlsplit(origin).netloc != request.headers.get("host"):
        return JSONResponse(status_code=403, content={"error": "Cross-origin requests are not allowed"})
    if request.url.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS") \
            and request.headers.get(API_HEADER) != "1":
        return JSONResponse(status_code=403, content={"error": "Missing X-Formatr header"})
    return await call_next(request)

# Serve frontend static files (PyInstaller bundle or source checkout)
if getattr(sys, 'frozen', False):
    bundle_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    frontend_path = os.path.join(bundle_dir, "frontend")
else:
    frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")

from backend import api, api_ops, desktop
app.include_router(api.router, prefix="/api")
app.include_router(api_ops.router, prefix="/api")

@app.get("/api/status")
def status():
    return {"status": "running", "message": "Engine online", "version": app.version, "output_dir": api.OUTPUT_DIR,
            "desktop": os.environ.get("FORMATR_DESKTOP") == "1", "accent": desktop.accent_palette()}

@app.get("/favicon.ico")
def favicon():
    return FileResponse(os.path.join(frontend_path, "logo.png"))

app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
