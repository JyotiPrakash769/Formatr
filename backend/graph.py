"""The format map: every converter is an edge "from format -> to format", and any file can be
converted to any reachable format by chaining edges (e.g. HEIC -> PNG -> PDF, EPUB -> PDF -> DOCX).

Adding one edge here makes a new format reachable from everything that already connects to it.
"""
import heapq
import os
import shutil
from dataclasses import dataclass, field
from typing import Callable

from backend.core import archive_tools, data_tools, media_tools, office_convert, pdf_tools
from backend.core.av_processor import AVProcessor
from backend.core.config_processor import ConfigProcessor
from backend.core.data_processor import DataProcessor
from backend.core.dev_processor import DevProcessor
from backend.core.doc_processor import DocProcessor
from backend.core.image_processor import ImageProcessor
from backend.core.pdf_processor import PDFProcessor

RAW = ["cr2", "cr3", "nef", "arw", "dng", "orf", "rw2", "raf", "pef", "srw"]
IMG_READ = ["png", "jpg", "webp", "bmp", "gif", "tiff", "ico", "heic", "avif", "psd", "svg", *RAW]
IMG_WRITE = ["png", "jpg", "webp", "avif", "bmp", "gif", "tiff", "ico"]
AUDIO = ["mp3", "wav", "m4a", "flac", "ogg", "aac", "opus", "wma"]
VIDEO = ["mp4", "mkv", "webm", "mov", "avi", "flv", "wmv", "mpg", "3gp", "ts"]
EBOOK = ["epub", "mobi", "fb2", "cbz", "xps"]
WORD = ["docx", "doc", "rtf", "odt"]
SHEET = ["xlsx", "xls", "ods"]
SLIDES = ["pptx", "ppt", "odp"]
ARCHIVE_IN = ["zip", "7z", "rar", "tar", "tar.gz", "tar.bz2", "tar.xz", "gz", "bz2", "xz"]

GROUPS = {
    "Images": IMG_WRITE,
    "Documents": ["pdf", "docx", "txt", "html"],
    "Data": ["csv", "tsv", "xlsx", "json", "yaml", "xml", "env"],
    "Audio": AUDIO,
    "Video": ["mp4", "mkv", "webm", "mov", "avi", "gif"],
    "Subtitles": ["srt", "vtt"],
    "Archives": ["zip", "7z", "tar.gz"],
}
LABELS = {"jpg": "JPG", "tar.gz": "TAR.GZ", "txt": "Text (TXT)", "docx": "Word (DOCX)", "xlsx": "Excel (XLSX)",
          "env": ".env", "html": "Web page (HTML)", "pdf": "PDF"}


@dataclass
class Edge:
    src: str
    dst: str
    cost: float
    label: str
    fn: Callable          # fn(src_path, work_dir, ctx) -> path | list[path]
    needs: str = ""       # "", "office", "word", "ffmpeg", "ocr"
    multi: bool = False   # may produce several files (a ZIP) -> nothing can follow it
    terminal: bool = False  # a sensible end point but a silly start (e.g. a GIF made from a video)
    first_only: bool = False  # only valid on the original file (a GIF that is really animated)


EDGES: list[Edge] = []


def edge(srcs, dsts, cost, label, needs="", multi=False, terminal=False, first_only=False):
    def register(fn):
        for s in ([srcs] if isinstance(srcs, str) else srcs):
            for d in ([dsts] if isinstance(dsts, str) else dsts):
                if s != d:
                    EDGES.append(Edge(s, d, cost, label, lambda src, work, ctx, _fn=fn, _d=d: _fn(src, work, ctx, _d),
                                      needs, multi, terminal, first_only))
        return fn
    return register


def _ext_out(src, work, ext):
    return os.path.join(work, os.path.splitext(os.path.basename(src))[0] + "." + ext)


def _as(path, work, ext):
    """Copy a file into `work` with the given extension (for converters that read by extension)."""
    dst = _ext_out(path, work, ext)
    if os.path.abspath(dst) != os.path.abspath(path):
        shutil.copyfile(path, dst)
    return dst


# ---------------------------------------------------------------- images
@edge(IMG_READ, IMG_WRITE, 1, "Convert image")
def _img(src, work, ctx, dst):
    return ImageProcessor.convert_image(src, dst.upper(), work)

@edge(IMG_READ, "pdf", 1, "Image to PDF")
def _img_pdf(src, work, ctx, dst):
    out = _ext_out(src, work, "pdf")
    if os.path.splitext(src)[1].lower() not in (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff"):
        src = ImageProcessor.convert_image(src, "PNG", work)
    PDFProcessor.convert_images_to_pdf([src], out)
    return out

@edge(IMG_READ, "docx", 2, "Image to Word")
def _img_docx(src, work, ctx, dst):
    if os.path.splitext(src)[1].lower() not in (".png", ".jpg", ".jpeg", ".bmp", ".gif"):
        src = ImageProcessor.convert_image(src, "PNG", work)
    return DocProcessor.create_docx_from_image(src, work)

@edge(IMG_READ, "txt", 3, "Read text (OCR)", needs="ocr")
def _img_txt(src, work, ctx, dst):
    from backend.core import ocr
    return ocr.ocr_to_text(src, work, ctx.progress)

# ---------------------------------------------------------------- PDF
@edge("pdf", ["png", "jpg"], 1, "PDF pages to images", multi=True)
def _pdf_img(src, work, ctx, dst):
    local = _as(src, work, "pdf")
    return PDFProcessor.convert_pdf_to_images(local, dst)

@edge("pdf", "txt", 1, "PDF to text")
def _pdf_txt(src, work, ctx, dst):
    if pdf_tools.has_text(src):
        return pdf_tools.to_text(src, work)
    from backend.core import ocr  # scanned PDF: no text layer, so read it
    if not ocr.available():
        raise ValueError("This PDF is scanned (no text). Text recognition isn't available on this PC.")
    return ocr.ocr_to_text(src, work, ctx.progress)

@edge("pdf", "docx", 2, "PDF to Word")
def _pdf_docx(src, work, ctx, dst):
    return office_convert.pdf_to_docx(src, work)

# ---------------------------------------------------------------- office & documents
@edge(WORD, "pdf", 1, "Word to PDF", needs="word")
def _word_pdf(src, work, ctx, dst):
    return office_convert.to_pdf(src, work)

@edge(SHEET, "pdf", 2, "Spreadsheet to PDF", needs="excel")
def _sheet_pdf(src, work, ctx, dst):
    return office_convert.to_pdf(src, work)

@edge(SLIDES, "pdf", 1, "Slides to PDF", needs="powerpoint")
def _slides_pdf(src, work, ctx, dst):
    return office_convert.to_pdf(src, work)

@edge("docx", "txt", 1, "Word to text")
def _docx_txt(src, work, ctx, dst):
    return office_convert.docx_to_text(src, work)

@edge(EBOOK, "pdf", 1, "E-book to PDF")
def _ebook_pdf(src, work, ctx, dst):
    return pdf_tools.ebook_to_pdf(_as(src, work, os.path.splitext(src)[1].lstrip(".") or "epub"), work)

@edge("md", "pdf", 1, "Markdown to PDF")
def _md_pdf(src, work, ctx, dst):
    return DevProcessor.md_to_pdf(src, work)

@edge("md", "html", 1, "Markdown to HTML")
def _md_html(src, work, ctx, dst):
    return data_tools.markdown_to_html(src, work)

@edge("html", "pdf", 1, "Web page to PDF")
def _html_pdf(src, work, ctx, dst):
    from xhtml2pdf import pisa
    out = _ext_out(src, work, "pdf")
    with open(src, "r", encoding="utf-8", errors="replace") as fin, open(out, "wb") as fout:
        if pisa.CreatePDF(fin.read(), dest=fout).err:
            raise RuntimeError("HTML to PDF conversion failed")
    return out

@edge("txt", "pdf", 1, "Text to PDF")
def _txt_pdf(src, work, ctx, dst):
    return pdf_tools.text_to_pdf(src, work)

# ---------------------------------------------------------------- data
@edge("csv", "json", 1, "CSV to JSON")
def _csv_json(src, work, ctx, dst):
    return DataProcessor.csv_to_json(src, work)

@edge("csv", "xlsx", 1, "CSV to Excel")
def _csv_xlsx(src, work, ctx, dst):
    return DataProcessor.csv_to_excel(src, work)

@edge("csv", "tsv", 1, "CSV to TSV")
def _csv_tsv(src, work, ctx, dst):
    return data_tools.delimited(src, work, "tsv")

@edge("tsv", "csv", 1, "TSV to CSV")
def _tsv_csv(src, work, ctx, dst):
    return data_tools.delimited(src, work, "csv")

@edge("json", "csv", 1, "JSON to CSV")
def _json_csv(src, work, ctx, dst):
    return DataProcessor.json_to_csv(src, work)

@edge(["json", "yaml", "xml"], ["json", "yaml", "xml"], 1, "Convert config")
def _config(src, work, ctx, dst):
    return DevProcessor.convert_config(_as(src, work, os.path.splitext(src)[1].lstrip(".")), dst, work)

@edge("toml", "json", 1, "TOML to JSON")
def _toml_json(src, work, ctx, dst):
    return ConfigProcessor.toml_to_json(src, work)

@edge("toml", "yaml", 1, "TOML to YAML")
def _toml_yaml(src, work, ctx, dst):
    return ConfigProcessor.toml_to_yaml(src, work)

@edge("env", "json", 1, ".env to JSON")
def _env_json(src, work, ctx, dst):
    return ConfigProcessor.env_to_json(src, work)

@edge("json", "env", 2, "JSON to .env")
def _json_env(src, work, ctx, dst):
    return ConfigProcessor.json_to_env(src, work)

@edge(["xlsx", "xls"], "csv", 1, "Excel to CSV")
def _xlsx_csv(src, work, ctx, dst):
    return DataProcessor.excel_to_csv(src, work)

@edge(["xlsx", "xls"], "json", 1, "Excel to JSON")
def _xlsx_json(src, work, ctx, dst):
    return DataProcessor.excel_to_json(src, work)

@edge("xls", "xlsx", 1, "Upgrade to XLSX")
def _xls_xlsx(src, work, ctx, dst):
    return DataProcessor.xls_to_xlsx(src, work)

@edge("sqlite", "xlsx", 1, "Database to Excel")
def _sqlite_xlsx(src, work, ctx, dst):
    return data_tools.sqlite_export(src, work, "xlsx")

@edge("sqlite", "csv", 1, "Database to CSV", multi=True)
def _sqlite_csv(src, work, ctx, dst):
    return data_tools.sqlite_export(src, work, "csv")

# ---------------------------------------------------------------- audio / video
@edge(AUDIO + VIDEO, AUDIO, 1, "Convert audio", needs="ffmpeg")
def _to_audio(src, work, ctx, dst):
    return AVProcessor.convert_media(src, dst, work, ctx.job_id)

@edge(VIDEO, [v for v in VIDEO if v not in ("flv", "3gp", "ts", "wmv", "mpg")], 1, "Convert video", needs="ffmpeg")
def _to_video(src, work, ctx, dst):
    return AVProcessor.convert_media(src, dst, work, ctx.job_id)

@edge("gif", ["mp4", "webm"], 2, "GIF to video", needs="ffmpeg", terminal=True, first_only=True)
def _gif_video(src, work, ctx, dst):
    mp4 = media_tools.gif_to_mp4(src, work, ctx.job_id)
    return mp4 if dst == "mp4" else AVProcessor.convert_media(mp4, dst, work, ctx.job_id)

@edge(VIDEO, "gif", 2, "Video to GIF", needs="ffmpeg", terminal=True)
def _to_gif(src, work, ctx, dst):
    return AVProcessor.video_to_gif(src, work, int(ctx.p("fps", 10)), int(ctx.p("width", 480)), ctx.job_id)

@edge("srt", "vtt", 1, "SRT to VTT")
def _srt_vtt(src, work, ctx, dst):
    return data_tools.srt_to_vtt(src, work)

@edge("vtt", "srt", 1, "VTT to SRT")
def _vtt_srt(src, work, ctx, dst):
    return data_tools.vtt_to_srt(src, work)

# ---------------------------------------------------------------- archives
@edge(ARCHIVE_IN, "zip", 1, "Extract to ZIP")
def _to_zip(src, work, ctx, dst):
    return archive_tools.extract(src, work, ctx.p("password", ""))

@edge("zip", ["7z", "tar.gz"], 1, "Repack archive")
def _repack(src, work, ctx, dst):
    folder = os.path.join(work, "repack")
    import zipfile
    with zipfile.ZipFile(src) as z:
        z.extractall(folder)
    files = [os.path.join(f, n) for f, _, ns in os.walk(folder) for n in ns]
    return archive_tools.create(files, work, dst, "", os.path.splitext(os.path.basename(src))[0])


# ---------------------------------------------------------------- routing
_caps_cache = {}


def _available(needs: str) -> bool:
    if not needs:
        return True
    if needs not in _caps_cache:
        if needs in ("word", "excel", "powerpoint"):
            caps = office_convert.capabilities()
            _caps_cache[needs] = caps[needs] or caps["libreoffice"]
        elif needs == "ffmpeg":
            _caps_cache[needs] = shutil.which("ffmpeg") is not None
        elif needs == "ocr":
            from backend.core import ocr
            _caps_cache[needs] = ocr.available()
        else:
            _caps_cache[needs] = False
    return _caps_cache[needs]


def _graph():
    g = {}
    for e in EDGES:
        if _available(e.needs):
            g.setdefault(e.src, []).append(e)
    return g


def routes_from(src: str, max_steps: int = 3) -> dict:
    """Cheapest route to every reachable format: {fmt: [Edge, ...]}."""
    g = _graph()
    best = {src: (0.0, [])}
    heap = [(0.0, 0, src, [])]
    counter = 0
    while heap:
        cost, _, fmt, path = heapq.heappop(heap)
        if cost > best.get(fmt, (float("inf"),))[0]:
            continue
        if path and (path[-1].multi or path[-1].terminal) or len(path) >= max_steps:
            continue
        for e in g.get(fmt, []):
            if e.first_only and path:
                continue
            c = cost + e.cost
            if c < best.get(e.dst, (float("inf"),))[0]:
                best[e.dst] = (c, path + [e])
                counter += 1
                heapq.heappush(heap, (c, counter, e.dst, path + [e]))
    return {fmt: p for fmt, (_, p) in best.items() if fmt != src}


def targets_for(src: str) -> list[dict]:
    """Grouped list for the "Convert to…" picker."""
    routes = routes_from(src)
    out, seen = [], set()
    for group, fmts in GROUPS.items():
        items = [{"format": f, "label": LABELS.get(f, f.upper()), "steps": [e.label for e in routes[f]],
                  "multi": routes[f][-1].multi} for f in fmts if f in routes and f not in seen]
        seen.update(i["format"] for i in items)
        if items:
            out.append({"group": group, "targets": items})
    return out


def convert(src: str, src_fmt: str, target: str, work: str, ctx):
    routes = routes_from(src_fmt)
    if target not in routes:
        raise ValueError(f"FORMATR can't convert {src_fmt.upper()} to {target.upper()} yet.")
    current = src
    steps = routes[target]
    for i, e in enumerate(steps):
        step_dir = os.path.join(work, f"step{i}")
        os.makedirs(step_dir, exist_ok=True)
        current = e.fn(current, step_dir, ctx)
        if isinstance(current, list) and i < len(steps) - 1:
            raise RuntimeError("Internal routing error")
    return current
