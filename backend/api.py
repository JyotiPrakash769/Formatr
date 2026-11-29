from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
import os
import shutil
import uuid
from backend.core.image_processor import ImageProcessor
from backend.core.pdf_processor import PDFProcessor
from backend.core.av_processor import AVProcessor
from backend.core.doc_processor import DocProcessor
from backend.core.archive_processor import ArchiveProcessor
from backend.core.dev_processor import DevProcessor
from backend.core.smart_detector import SmartDetector
from backend.core.data_processor import DataProcessor
from backend.core.code_formatter import CodeFormatter
from backend.core.office_processor import OfficeProcessor
from backend.core.config_processor import ConfigProcessor

import tempfile
import time
from pydantic import BaseModel
from backend import settings, jobs
from backend.core.translator import translate_code
from backend.core import preview


import subprocess
import platform

router = APIRouter()

@router.post("/open-output-folder")
def open_output_folder():
    path = OUTPUT_DIR
    if platform.system() == "Windows":
        os.startfile(path)
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
    return {"message": "Folder opened"}

class RevealRequest(BaseModel):
    filename: str

@router.post("/reveal")
def reveal_output_file(request: RevealRequest):
    """Open the output folder with the given output file selected (Windows), else just the folder."""
    name = os.path.basename(request.filename.replace("\\", "/"))
    path = os.path.join(OUTPUT_DIR, name)
    if name and os.path.isfile(path) and platform.system() == "Windows":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        return {"message": "File shown"}
    return open_output_folder()

@router.post("/resize/image")
def resize_image(file: UploadFile = File(...), width: int = Form(None), height: int = Form(None), percentage: int = Form(None)):
    try:
        input_path = save_upload(file)
        # Fix filename
        temp_renamed = input_path
        
        output_path = ImageProcessor.resize_image(temp_renamed, width, height, percentage)
        
        # Move to output
        final_path = os.path.join(OUTPUT_DIR, os.path.basename(output_path))
        shutil.move(output_path, final_path)
        
        return FileResponse(final_path, filename=os.path.basename(final_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/compress/pdf")
def compress_pdf(file: UploadFile = File(...), level: str = Form("medium")):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = PDFProcessor.compress_pdf(temp_renamed, level)
        
        final_path = os.path.join(OUTPUT_DIR, os.path.basename(output_path))
        shutil.move(output_path, final_path)
        
        return FileResponse(final_path, filename=os.path.basename(final_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

# Use system temp directory for uploads to avoid permission errors
TEMP_DIR = os.path.join(tempfile.gettempdir(), "formatr_uploads")
OUTPUT_DIR = settings.get("output_dir")
UPLOAD_MAX_AGE = 30 * 60  # seconds an upload's temp folder is kept after it was created

def _ensure_output_dir():
    global OUTPUT_DIR
    try:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
    except OSError:
        # The saved folder is gone (e.g. an unplugged drive): fall back to the default
        OUTPUT_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "FORMATR_Output")
        os.makedirs(OUTPUT_DIR, exist_ok=True)

def clean_temp(max_age: float = UPLOAD_MAX_AGE):
    """Delete upload folders older than max_age seconds (0 = all of them)."""
    if not os.path.isdir(TEMP_DIR):
        return
    cutoff = time.time() - max_age
    from backend.ops import ACTIVE
    for entry in os.scandir(TEMP_DIR):
        if os.path.normcase(entry.path) in ACTIVE:
            continue  # a running conversion is using it
        try:
            if entry.stat().st_mtime <= cutoff:
                if entry.is_dir(follow_symlinks=False):
                    shutil.rmtree(entry.path, ignore_errors=True)
                else:
                    os.remove(entry.path)
        except OSError:
            pass  # in use right now; the next sweep gets it

os.makedirs(TEMP_DIR, exist_ok=True)
_ensure_output_dir()
clean_temp(3600)  # leftovers from earlier runs (not ones a command-line run may be using now)

_last_sweep = 0.0

def save_upload(file: UploadFile) -> str:
    global _last_sweep
    if time.time() - _last_sweep > 60:
        _last_sweep = time.time()
        clean_temp()
    _ensure_output_dir()
    # Keep the original filename (so outputs are named after it) inside a unique
    # folder per upload, so same-named uploads don't collide.
    safe_name = os.path.basename((file.filename or "upload").replace("\\", "/")) or "upload"
    upload_dir = os.path.join(TEMP_DIR, uuid.uuid4().hex)
    os.makedirs(upload_dir, exist_ok=True)
    path = os.path.join(upload_dir, safe_name)
    with open(path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return path

@router.post("/convert/image")
def convert_image(file: UploadFile = File(...), target_format: str = Form(...)):
    try:
        input_path = save_upload(file)
        # Fix filename to original for output
        temp_renamed = input_path
        
        output_path = ImageProcessor.convert_image(temp_renamed, target_format, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/compress/image")
def compress_image(file: UploadFile = File(...), size_kb: int = Form(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = ImageProcessor.compress_image(temp_renamed, size_kb)
        
        # If output is None (e.g. SVG without compress logic), handle gracefully
        # For now, we assume compress_image handles what it can.
        
        # Move to output dir
        final_path = os.path.join(OUTPUT_DIR, os.path.basename(output_path))
        shutil.move(output_path, final_path)
        
        return FileResponse(final_path, filename=os.path.basename(final_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/pdf-to-image")
def pdf_to_image(file: UploadFile = File(...), format: str = Form("png")):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_paths = PDFProcessor.convert_pdf_to_images(temp_renamed, format)
        
        # If multiple files, zip them
        if len(output_paths) > 1:
            zip_path = os.path.join(OUTPUT_DIR, f"{os.path.splitext(os.path.basename(input_path))[0]}_images.zip")
            ArchiveProcessor.create_zip(output_paths, zip_path)
            return FileResponse(zip_path, filename=os.path.basename(zip_path))
        else:
            final_path = os.path.join(OUTPUT_DIR, os.path.basename(output_paths[0]))
            shutil.move(output_paths[0], final_path)
            return FileResponse(final_path, filename=os.path.basename(final_path))
            
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

def _run_job(job_id, work):
    """Run a long conversion with progress tracking and cancellation."""
    jobs.start(job_id)
    try:
        output_path = work()
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except jobs.Cancelled:
        return JSONResponse(status_code=499, content={"error": "Cancelled", "cancelled": True})
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
    finally:
        jobs.finish(job_id)

@router.post("/convert/media")
def convert_media(file: UploadFile = File(...), target_format: str = Form(...), job_id: str = Form(None)):
    input_path = save_upload(file)
    return _run_job(job_id, lambda: AVProcessor.convert_media(input_path, target_format, OUTPUT_DIR, job_id))

@router.post("/convert/doc")
def convert_doc(file: UploadFile = File(...), target_format: str = Form("pdf")):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = DocProcessor.convert_document(temp_renamed, target_format, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/image-to-pdf")
def image_to_pdf(file: UploadFile = File(...), percentage: int = Form(100)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        # Resize first if needed using existing method logic (skipping extra API call)
        processed_image = temp_renamed
        if percentage < 100:
             processed_image = ImageProcessor.resize_image(temp_renamed, percentage=percentage)
        
        # Use PDFProcessor to convert single image to PDF
        # We can reuse `convert_images_to_pdf` logic for a list of 1
        output_pdf = os.path.join(OUTPUT_DIR, f"{os.path.splitext(os.path.basename(input_path))[0]}.pdf")
        PDFProcessor.convert_images_to_pdf([processed_image], output_pdf)
        
        return FileResponse(output_pdf, filename=os.path.basename(output_pdf))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/image-to-docx")
def image_to_docx(file: UploadFile = File(...), percentage: int = Form(100)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        processed_image = temp_renamed
        if percentage < 100:
             processed_image = ImageProcessor.resize_image(temp_renamed, percentage=percentage)
             
        output_docx = DocProcessor.create_docx_from_image(processed_image, OUTPUT_DIR)
        
        return FileResponse(output_docx, filename=os.path.basename(output_docx))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/docx-to-image")
def docx_to_image(file: UploadFile = File(...), format: str = Form("png")):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        # Step 1: DOCX -> PDF
        # Use a temporary dir for intermediate PDF
        pdf_path = DocProcessor.convert_document(temp_renamed, "pdf", TEMP_DIR)
        
        # Step 2: PDF -> Images
        output_paths = PDFProcessor.convert_pdf_to_images(pdf_path, format)
        
        # Zip or Single
        if len(output_paths) > 1:
            zip_path = os.path.join(OUTPUT_DIR, f"{os.path.splitext(os.path.basename(input_path))[0]}_images.zip")
            ArchiveProcessor.create_zip(output_paths, zip_path)
            # Move images to output for reference or keep in temp?
            # Existing logic saves images in `TEMP_DIR` effectively because PDF was in TEMP_DIR. 
            # Actually PDFProcessor saves images in `os.path.dirname(file_path)`.
            # So images are in TEMP_DIR.
            return FileResponse(zip_path, filename=os.path.basename(zip_path))
        else:
            final_path = os.path.join(OUTPUT_DIR, os.path.basename(output_paths[0]))
            shutil.move(output_paths[0], final_path)
            return FileResponse(final_path, filename=os.path.basename(final_path))
            
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

class AnalyzeRequest(BaseModel):
    filename: str

@router.post("/analyze")
def analyze_file(request: AnalyzeRequest):
    return SmartDetector.analyze_file(request.filename)

@router.post("/convert/archive")
def convert_archive(file: UploadFile = File(...), target_format: str = Form(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = ArchiveProcessor.convert_archive(temp_renamed, target_format, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/extract/images")
def extract_images(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        ext = os.path.splitext(os.path.basename(input_path))[1].lower()
        output_paths = []
        
        if ext == '.pdf':
            output_paths = PDFProcessor.convert_pdf_to_images(temp_renamed, "png") # Default to PNG
        elif ext == '.docx':
            output_paths = DocProcessor.extract_images_from_docx(temp_renamed, OUTPUT_DIR)
        else:
             return JSONResponse(status_code=400, content={"error": "Unsupported file type for image extraction"})

        if not output_paths:
             return JSONResponse(status_code=404, content={"error": "No images found in document"})

        if len(output_paths) > 1:
            zip_path = os.path.join(OUTPUT_DIR, f"{os.path.splitext(os.path.basename(input_path))[0]}_extracted_images.zip")
            ArchiveProcessor.create_zip(output_paths, zip_path)
            return FileResponse(zip_path, filename=os.path.basename(zip_path))
        else:
            return FileResponse(output_paths[0], filename=os.path.basename(output_paths[0]))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/extract/audio")
def extract_audio(file: UploadFile = File(...), format: str = Form("mp3"), job_id: str = Form(None)):
    # FFmpeg extracts the soundtrack when converting a video to an audio format
    input_path = save_upload(file)
    return _run_job(job_id, lambda: AVProcessor.convert_media(input_path, format, OUTPUT_DIR, job_id))

@router.post("/dev/convert-config")
def dev_convert_config(file: UploadFile = File(...), target_format: str = Form(...)):
    try:
        input_path = save_upload(file)
        output_path = DevProcessor.convert_config(input_path, target_format, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/dev/base64")
def dev_base64(file: UploadFile = File(...), action: str = Form(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        if action == 'encode':
            output_path = DevProcessor.base64_encode(temp_renamed, OUTPUT_DIR)
        else:
            output_path = DevProcessor.base64_decode(temp_renamed, OUTPUT_DIR)
            
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/dev/md-to-pdf")
def dev_md_to_pdf(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = DevProcessor.md_to_pdf(temp_renamed, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

class TranslationRequest(BaseModel):
    source_lang: str
    target_lang: str
    code: str

@router.post("/dev/translate")
def dev_translate(request: TranslationRequest):
    key = settings.get("anthropic_api_key")
    if not key:
        return JSONResponse(status_code=400, content={
            "error": "Add an Anthropic API key in Settings to use the code translator.", "needs_key": True})
    try:
        return {"result": translate_code(request.code, request.source_lang, request.target_lang, key)}
    except Exception as e:
        return JSONResponse(status_code=502, content={"error": str(e)})

# ===== APP / SETTINGS ENDPOINTS =====

class SettingsUpdate(BaseModel):
    output_dir: str | None = None
    check_updates: bool | None = None
    anthropic_api_key: str | None = None

def _public_settings() -> dict:
    s = settings.load()
    return {
        "output_dir": OUTPUT_DIR,
        "check_updates": s["check_updates"],
        "has_api_key": bool(s["anthropic_api_key"]),
    }

@router.get("/settings")
def get_settings():
    return _public_settings()

@router.post("/settings")
def update_settings(update: SettingsUpdate):
    global OUTPUT_DIR
    changes = {}
    if update.output_dir is not None:
        path = os.path.abspath(os.path.expanduser(update.output_dir.strip()))
        try:
            os.makedirs(path, exist_ok=True)
            probe = os.path.join(path, ".formatr_write_test")
            with open(probe, "w") as f:
                f.write("ok")
            os.remove(probe)
        except OSError as e:
            return JSONResponse(status_code=400, content={"error": f"Can't save files in that folder: {e.strerror or e}"})
        changes["output_dir"] = path
        OUTPUT_DIR = path
    if update.check_updates is not None:
        changes["check_updates"] = update.check_updates
    if update.anthropic_api_key is not None:
        changes["anthropic_api_key"] = update.anthropic_api_key.strip()
    settings.save(changes)
    return _public_settings()

@router.get("/preview/{name}")
def preview_output(name: str, size: int = 720):
    """PNG preview of a converted file in the output folder (first page / first frame)."""
    path = os.path.join(OUTPUT_DIR, os.path.basename(name))
    if not os.path.isfile(path) or not preview.can_preview(path):
        return JSONResponse(status_code=404, content={"error": "No preview"})
    try:
        return Response(preview.render_png(path, max(64, min(size, 1600))), media_type="image/png",
                        headers={"Cache-Control": "no-store"})
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/preview")
def preview_upload(file: UploadFile = File(...), size: int = Form(720)):
    """PNG preview of an uploaded file, used for the 'before' side of a comparison."""
    path = save_upload(file)
    if not preview.can_preview(path):
        return JSONResponse(status_code=415, content={"error": "No preview for this file type"})
    try:
        return Response(preview.render_png(path, max(64, min(size, 1600))), media_type="image/png")
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.get("/capabilities")
def capabilities():
    """What optional helpers this PC has, so the UI can explain instead of failing."""
    return {
        "word": DocProcessor.word_available(),
        "libreoffice": DocProcessor.get_soffice_path() is not None,
        "ffmpeg": shutil.which("ffmpeg") is not None,
    }

@router.get("/progress/{job_id}")
def job_progress(job_id: str):
    return jobs.get(job_id)

@router.post("/cancel/{job_id}")
def cancel_job(job_id: str):
    return {"cancelled": jobs.cancel(job_id)}

def _startup_file():
    path = os.environ.get("FORMATR_OPEN_FILE")
    return path if path and os.path.isfile(path) else None

@router.get("/startup-file")
def startup_file():
    """The file FORMATR was opened with (Explorer's right-click "Convert with FORMATR")."""
    path = _startup_file()
    if not path:
        return {"file": None}
    return {"file": {"name": os.path.basename(path), "size": os.path.getsize(path)}}

@router.get("/startup-file/content")
def startup_file_content():
    path = _startup_file()
    if not path:
        return JSONResponse(status_code=404, content={"error": "No file"})
    os.environ.pop("FORMATR_OPEN_FILE", None)  # hand it over once; a reload starts empty
    return FileResponse(path, filename=os.path.basename(path))

# ===== PHASE 1 ENDPOINTS =====

@router.post("/convert/csv-to-json")
def convert_csv_to_json(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = DataProcessor.csv_to_json(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/json-to-csv")
def convert_json_to_csv(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = DataProcessor.json_to_csv(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/csv-to-excel")
def convert_csv_to_excel(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = DataProcessor.csv_to_excel(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/excel-to-csv")
def convert_excel_to_csv(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = DataProcessor.excel_to_csv(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/video-to-gif")
def convert_video_to_gif(file: UploadFile = File(...), fps: int = Form(10), width: int = Form(480), job_id: str = Form(None)):
    input_path = save_upload(file)
    return _run_job(job_id, lambda: AVProcessor.video_to_gif(input_path, OUTPUT_DIR, fps, width, job_id))

@router.post("/format/beautify-js")
def beautify_js(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = CodeFormatter.beautify_js(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/format/minify-js")
def minify_js(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = CodeFormatter.minify_js(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/format/beautify-css")
def beautify_css(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = CodeFormatter.beautify_css(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/format/minify-css")
def minify_css(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = CodeFormatter.minify_css(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/format/beautify-html")
def beautify_html(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = CodeFormatter.beautify_html(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/format/minify-html")
def minify_html(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = CodeFormatter.minify_html(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/html-to-pdf")
def html_to_pdf(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        # Read HTML content
        with open(temp_renamed, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Convert to PDF using xhtml2pdf
        from xhtml2pdf import pisa
        output_path = os.path.join(OUTPUT_DIR, f"{os.path.splitext(os.path.basename(input_path))[0]}.pdf")
        
        with open(output_path, "wb") as pdf_file:
            pisa_status = pisa.CreatePDF(html_content, dest=pdf_file)
        
        if pisa_status.err:
            raise Exception("HTML to PDF conversion failed")
        
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


# ===== PHASE 2 TIER 1 ENDPOINTS =====

@router.post("/convert/excel-to-json")
def convert_excel_to_json(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = DataProcessor.excel_to_json(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/xls-to-xlsx")
def convert_xls_to_xlsx(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = DataProcessor.xls_to_xlsx(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/extract/pptx-images")
def extract_pptx_images(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_folder = OfficeProcessor.extract_pptx_images(temp_renamed, OUTPUT_DIR)
        
        # Create a ZIP of the extracted images
        import shutil
        zip_path = shutil.make_archive(output_folder, 'zip', output_folder)
        return FileResponse(zip_path, filename=os.path.basename(zip_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/extract/pptx-text")
def extract_pptx_text(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = OfficeProcessor.extract_pptx_text(temp_renamed, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/info/pptx")
def get_pptx_info(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = OfficeProcessor.get_pptx_info(temp_renamed, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/toml-to-json")
def convert_toml_to_json(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = ConfigProcessor.toml_to_json(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/toml-to-yaml")
def convert_toml_to_yaml(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = ConfigProcessor.toml_to_yaml(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/env-to-json")
def convert_env_to_json(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = ConfigProcessor.env_to_json(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/json-to-env")
def convert_json_to_env(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = ConfigProcessor.json_to_env(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/validate/env")
def validate_env(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        output_path = ConfigProcessor.validate_env(input_path, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/convert/7z-to-zip")
def convert_7z_to_zip(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_path = ArchiveProcessor.convert_7z_to_zip(temp_renamed, OUTPUT_DIR)
        return FileResponse(output_path, filename=os.path.basename(output_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

@router.post("/extract/7z")
def extract_7z(file: UploadFile = File(...)):
    try:
        input_path = save_upload(file)
        temp_renamed = input_path
        
        output_folder = ArchiveProcessor.extract_7z(temp_renamed, OUTPUT_DIR)
        
        # Create a ZIP of the extracted contents
        import shutil
        zip_path = shutil.make_archive(output_folder, 'zip', output_folder)
        return FileResponse(zip_path, filename=os.path.basename(zip_path))
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

