"""Every FORMATR tool as an operation (ids match the tool cards in frontend/app.js)."""
import os

from backend import graph
from backend.core import archive_tools, data_tools, media_tools, office_convert, pdf_tools
from backend.core.archive_processor import ArchiveProcessor
from backend.core.av_processor import AVProcessor
from backend.core.code_formatter import CodeFormatter
from backend.core.config_processor import ConfigProcessor
from backend.core.data_processor import DataProcessor
from backend.core.dev_processor import DevProcessor
from backend.core.doc_processor import DocProcessor
from backend.core.image_processor import ImageProcessor
from backend.core.office_processor import OfficeProcessor
from backend.core.pdf_processor import PDFProcessor
from backend.ops import Ctx, detected_inputs, op


def _num(ctx: Ctx, name, default, kind=float, lo=None, hi=None):
    try:
        v = kind(ctx.p(name, default))
    except (TypeError, ValueError):
        raise ValueError(f"“{ctx.p(name)}” isn't a valid number.")
    if lo is not None and v < lo or hi is not None and v > hi:
        raise ValueError(f"Choose a value between {lo} and {hi}.")
    return v


# ---------------------------------------------------------------- universal
@op("convert", "Convert to…", long=True)
def convert(ctx: Ctx):
    target = str(ctx.p("target", "")).lower().lstrip(".")
    if not target:
        raise ValueError("Choose a format to convert to.")
    src, fmt = detected_inputs(ctx)
    if fmt == target:
        raise ValueError(f"This file is already {target.upper()}.")
    return graph.convert(src, fmt, target, ctx.work, ctx)


# ---------------------------------------------------------------- images
@op("img-convert", "Convert image")
def img_convert(ctx):
    src, _ = detected_inputs(ctx)
    return ImageProcessor.convert_image(src, str(ctx.p("target_format", "PNG")).upper(), ctx.work)

@op("img-compress", "Compress to a size")
def img_compress(ctx):
    return ImageProcessor.compress_image(ctx.local(0), _num(ctx, "size_kb", 500, int, 1))

@op("img-resize", "Resize")
def img_resize(ctx):
    return ImageProcessor.resize_image(ctx.local(0), percentage=_num(ctx, "percentage", 50, int, 1, 100))

@op("img-to-doc", "Image to PDF or Word")
def img_to_doc(ctx):
    src = ctx.local(0)
    pct = _num(ctx, "percentage", 100, int, 1, 100)
    if pct < 100:
        src = ImageProcessor.resize_image(src, percentage=pct)
    return graph.convert(src, os.path.splitext(src)[1].lstrip(".").lower().replace("jpeg", "jpg"),
                         "docx" if ctx.p("output") == "docx" else "pdf", ctx.work, ctx)

@op("img-strip", "Remove hidden photo data")
def img_strip(ctx):
    return ImageProcessor.strip_metadata(ctx.named(0), ctx.work)

@op("ocr", "Text recognition (OCR)", long=True)
def ocr_op(ctx):
    from backend.core import ocr
    if not ocr.available():
        raise ValueError("Windows text recognition isn't available. Add a language in Settings › Time & language.")
    src, fmt = detected_inputs(ctx)
    if fmt != "pdf" and fmt not in graph.IMG_READ:
        raise ValueError("Choose an image or a PDF.")
    return ocr.ocr_to_pdf(src, ctx.work, ctx.progress) if ctx.p("output") == "pdf" else ocr.ocr_to_text(src, ctx.work, ctx.progress)


# ---------------------------------------------------------------- documents
@op("pdf-compress", "Compress PDF")
def pdf_compress(ctx):
    return PDFProcessor.compress_pdf(ctx.local(0), str(ctx.p("level", "medium")))

@op("pdf-to-images", "PDF to images")
def pdf_to_images(ctx):
    ctx.zip_name = os.path.splitext(ctx.inputs[0][1])[0] + "_pages"
    return PDFProcessor.convert_pdf_to_images(ctx.local(0), str(ctx.p("format", "png")))

@op("office-to-pdf", "Office to PDF")
def office_to_pdf(ctx):
    return office_convert.to_pdf(ctx.named(0), ctx.work)

@op("word-to-pdf", "Word to PDF")
def word_to_pdf(ctx):
    return office_convert.to_pdf(ctx.named(0), ctx.work)

@op("word-to-images", "Word to images")
def word_to_images(ctx):
    pdf = office_convert.to_pdf(ctx.named(0), ctx.work)
    ctx.zip_name = os.path.splitext(ctx.inputs[0][1])[0] + "_pages"
    return PDFProcessor.convert_pdf_to_images(pdf, str(ctx.p("format", "png")))

@op("extract-images", "Extract images")
def extract_images(ctx):
    src, fmt = detected_inputs(ctx)
    ctx.zip_name = os.path.splitext(ctx.inputs[0][1])[0] + "_images"
    if fmt == "pdf":
        return PDFProcessor.convert_pdf_to_images(ctx.local(0), "png")
    if fmt == "docx":
        images = DocProcessor.extract_images_from_docx(src, ctx.work)
        if not images:
            raise ValueError("No images found in this document.")
        return images
    raise ValueError("Choose a PDF or Word file.")

@op("pptx-tools", "PowerPoint tools")
def pptx_tools(ctx):
    src = ctx.named(0)
    action = ctx.p("action", "images")
    if action == "text":
        return OfficeProcessor.extract_pptx_text(src, ctx.work)
    if action == "info":
        return OfficeProcessor.get_pptx_info(src, ctx.work)
    folder = OfficeProcessor.extract_pptx_images(src, ctx.work)
    files = [os.path.join(folder, f) for f in sorted(os.listdir(folder))]
    if not files:
        raise ValueError("No images found in this presentation.")
    ctx.zip_name = os.path.splitext(ctx.inputs[0][1])[0] + "_images"
    return files

@op("md-to-pdf", "Markdown to PDF")
def md_to_pdf(ctx):
    return DevProcessor.md_to_pdf(ctx.named(0), ctx.work)

@op("html-to-pdf", "Web page to PDF")
def html_to_pdf(ctx):
    return graph.convert(ctx.named(0), "html", "pdf", ctx.work, ctx)

@op("ebook-to-pdf", "E-book to PDF")
def ebook_to_pdf(ctx):
    src, _ = detected_inputs(ctx)
    return pdf_tools.ebook_to_pdf(src, ctx.work)

@op("pdf-to-word", "PDF to Word")
def pdf_to_word(ctx):
    return office_convert.pdf_to_docx(ctx.named(0), ctx.work)

@op("pdf-to-text", "PDF to text", long=True)
def pdf_to_text(ctx):
    return graph.convert(ctx.named(0), "pdf", "txt", ctx.work, ctx)


# ---------------------------------------------------------------- PDF toolkit
@op("pdf-merge", "Merge PDFs", multi=True)
def pdf_merge(ctx):
    return pdf_tools.merge([ctx.named(i) for i in range(len(ctx.inputs))], ctx.work, str(ctx.p("name", "merged")).strip())

@op("pdf-split", "Split PDF")
def pdf_split(ctx):
    ctx.zip_name = os.path.splitext(ctx.inputs[0][1])[0] + "_split"
    return pdf_tools.split(ctx.named(0), ctx.work, str(ctx.p("mode", "every")), str(ctx.p("ranges", "")))

@op("pdf-rotate", "Rotate pages")
def pdf_rotate(ctx):
    return pdf_tools.rotate(ctx.named(0), ctx.work, _num(ctx, "angle", 90, int), str(ctx.p("pages", "all")))

@op("pdf-pages", "Reorder or delete pages")
def pdf_pages(ctx):
    return pdf_tools.select_pages(ctx.named(0), ctx.work, str(ctx.p("pages", "")))

@op("pdf-number", "Add page numbers")
def pdf_number(ctx):
    return pdf_tools.add_page_numbers(ctx.named(0), ctx.work, str(ctx.p("position", "bottom-center")),
                                      _num(ctx, "start", 1, int, 0), str(ctx.p("format", "{n}")))

@op("pdf-watermark", "Watermark")
def pdf_watermark(ctx):
    return pdf_tools.watermark(ctx.named(0), ctx.work, str(ctx.p("text", "")), _num(ctx, "opacity", 15, int, 1, 100) / 100)

@op("pdf-protect", "Add a password")
def pdf_protect(ctx):
    return pdf_tools.protect(ctx.named(0), ctx.work, str(ctx.p("password", "")))

@op("pdf-unlock", "Remove a password")
def pdf_unlock(ctx):
    return pdf_tools.unlock(ctx.named(0), ctx.work, str(ctx.p("password", "")))


# ---------------------------------------------------------------- data
@op("csv-excel", "CSV to Excel")
def csv_excel(ctx):
    return DataProcessor.csv_to_excel(ctx.named(0), ctx.work)

@op("excel-csv", "Excel to CSV")
def excel_csv(ctx):
    src = ctx.named(0)
    if ctx.p("sheets") == "all" and not src.lower().endswith(".xls"):
        return data_tools.excel_all_sheets_csv(src, ctx.work)
    return DataProcessor.excel_to_csv(src, ctx.work)

@op("csv-json", "CSV to JSON")
def csv_json(ctx):
    return DataProcessor.csv_to_json(ctx.named(0), ctx.work)

@op("excel-json", "Excel to JSON")
def excel_json(ctx):
    src = ctx.named(0)
    if ctx.p("sheets") == "all" and not src.lower().endswith(".xls"):
        return data_tools.excel_all_sheets_json(src, ctx.work)
    return DataProcessor.excel_to_json(src, ctx.work)

@op("json-csv", "JSON to CSV")
def json_csv(ctx):
    return DataProcessor.json_to_csv(ctx.named(0), ctx.work)

@op("xls-xlsx", "Upgrade XLS to XLSX")
def xls_xlsx(ctx):
    return DataProcessor.xls_to_xlsx(ctx.named(0), ctx.work)

@op("sqlite-export", "Export a database")
def sqlite_export(ctx):
    return data_tools.sqlite_export(ctx.named(0), ctx.work, str(ctx.p("format", "xlsx")))

@op("subtitles", "Convert subtitles")
def subtitles(ctx):
    src, fmt = detected_inputs(ctx)
    target = str(ctx.p("target", "vtt"))
    if fmt not in ("srt", "vtt"):
        raise ValueError("Choose an SRT or VTT subtitle file.")
    if fmt == target:
        raise ValueError(f"This file is already {target.upper()}.")
    return data_tools.srt_to_vtt(src, ctx.work) if target == "vtt" else data_tools.vtt_to_srt(src, ctx.work)


# ---------------------------------------------------------------- developer
@op("config-convert", "Convert config")
def config_convert(ctx):
    return DevProcessor.convert_config(ctx.named(0), str(ctx.p("target_format", "json")), ctx.work)

@op("toml-convert", "Convert TOML")
def toml_convert(ctx):
    src = ctx.named(0)
    return ConfigProcessor.toml_to_yaml(src, ctx.work) if ctx.p("target") == "yaml" else ConfigProcessor.toml_to_json(src, ctx.work)

@op("env-tools", ".env tools")
def env_tools(ctx):
    src = ctx.named(0)
    action = ctx.p("action", "validate")
    if action == "to-json":
        return ConfigProcessor.env_to_json(src, ctx.work)
    if action == "from-json":
        return ConfigProcessor.json_to_env(src, ctx.work)
    return ConfigProcessor.validate_env(src, ctx.work)

@op("code-format", "Format code")
def code_format(ctx):
    src = ctx.named(0)
    lang = {".js": "js", ".mjs": "js", ".cjs": "js", ".css": "css", ".html": "html", ".htm": "html"}.get(
        os.path.splitext(src)[1].lower())
    if not lang:
        raise ValueError("Choose a .js, .css or .html file.")
    action = "minify" if ctx.p("action") == "minify" else "beautify"
    return getattr(CodeFormatter, f"{action}_{lang}")(src, ctx.work)

@op("base64", "Base64")
def base64_op(ctx):
    src = ctx.named(0)
    return DevProcessor.base64_decode(src, ctx.work) if ctx.p("action") == "decode" else DevProcessor.base64_encode(src, ctx.work)


# ---------------------------------------------------------------- audio
@op("audio-convert", "Convert audio", long=True)
def audio_convert(ctx):
    return AVProcessor.convert_media(ctx.named(0), str(ctx.p("target_format", "mp3")), ctx.work, ctx.job_id)

@op("audio-trim", "Trim audio", long=True)
def audio_trim(ctx):
    return media_tools.audio_trim(ctx.named(0), ctx.work, ctx.p("start"), ctx.p("end"), ctx.job_id)

@op("audio-normalize", "Even out volume", long=True)
def audio_normalize(ctx):
    return media_tools.normalize(ctx.named(0), ctx.work, ctx.job_id)

@op("audio-bitrate", "Change audio quality", long=True)
def audio_bitrate(ctx):
    return media_tools.change_bitrate(ctx.named(0), ctx.work, _num(ctx, "bitrate", 128, int, 32, 320), ctx.job_id)

@op("audio-silence", "Remove silence", long=True)
def audio_silence(ctx):
    return media_tools.remove_silence(ctx.named(0), ctx.work, _num(ctx, "threshold", -45, int, -80, -10), job_id=ctx.job_id)


# ---------------------------------------------------------------- video
@op("video-convert", "Convert video", long=True)
def video_convert(ctx):
    return AVProcessor.convert_media(ctx.named(0), str(ctx.p("target_format", "mp4")), ctx.work, ctx.job_id)

@op("extract-audio", "Extract audio", long=True)
def extract_audio(ctx):
    return AVProcessor.convert_media(ctx.named(0), str(ctx.p("format", "mp3")), ctx.work, ctx.job_id)

@op("video-gif", "Video to GIF", long=True)
def video_gif(ctx):
    return AVProcessor.video_to_gif(ctx.named(0), ctx.work, _num(ctx, "fps", 10, int, 1, 60), _num(ctx, "width", 480, int, 16, 4096), ctx.job_id)

@op("video-compress", "Compress video to a size", long=True)
def video_compress(ctx):
    return media_tools.compress_video_to_size(ctx.named(0), ctx.work, _num(ctx, "target_mb", 25, float, 0.5), ctx.job_id)

@op("video-trim", "Trim video", long=True)
def video_trim(ctx):
    return media_tools.trim(ctx.named(0), ctx.work, ctx.p("start"), ctx.p("end"), ctx.p("mode", "precise") != "fast", ctx.job_id)

@op("video-resize", "Change resolution", long=True)
def video_resize(ctx):
    return media_tools.resize_video(ctx.named(0), ctx.work, _num(ctx, "height", 720, int, 144, 4320), ctx.job_id)

@op("video-mute", "Remove sound", long=True)
def video_mute(ctx):
    return media_tools.mute(ctx.named(0), ctx.work, ctx.job_id)

@op("video-frames", "Save frames as images", long=True)
def video_frames(ctx):
    ctx.zip_name = os.path.splitext(ctx.inputs[0][1])[0] + "_frames"
    return media_tools.extract_frames(ctx.named(0), ctx.work, _num(ctx, "every", 1, float, 0.04, 3600),
                                      str(ctx.p("format", "jpg")), ctx.job_id)


# ---------------------------------------------------------------- archives
@op("archive-convert", "Repack archive")
def archive_convert(ctx):
    src, fmt = detected_inputs(ctx)
    target = str(ctx.p("target_format", "zip"))
    if fmt in ("zip", "tar", "tar.gz", "tar.bz2", "tar.xz") and target in ("zip", "gztar", "tar"):
        return ArchiveProcessor.convert_archive(ctx.local(0), target, ctx.work)
    zipped = archive_tools.extract(src, ctx.work)
    if target == "zip":
        return zipped
    return graph.convert(zipped, "zip", {"gztar": "tar.gz"}.get(target, target), ctx.work, ctx)

@op("archive-extract", "Extract any archive")
def archive_extract(ctx):
    src, _ = detected_inputs(ctx)
    return archive_tools.extract(src, ctx.work, str(ctx.p("password", "")))

@op("7z-zip", "7z to ZIP")
def seven_zip(ctx):
    src, _ = detected_inputs(ctx)
    return archive_tools.extract(src, ctx.work)

@op("archive-create", "Create an archive", multi=True)
def archive_create(ctx):
    return archive_tools.create([ctx.named(i) for i in range(len(ctx.inputs))], ctx.work,
                                str(ctx.p("format", "zip")), str(ctx.p("password", "")), str(ctx.p("name", "")).strip())
