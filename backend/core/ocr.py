"""Text recognition with Windows' built-in OCR engine (Windows.Media.Ocr): no downloads.

ocr_to_text: images/PDFs -> .txt
ocr_to_pdf:  images/PDFs -> searchable PDF (original pages + invisible, selectable text)
"""
import asyncio
import io
import os

import fitz  # PyMuPDF
from PIL import Image

from backend.core.image_processor import ImageProcessor

RENDER_DPI = 200


def available() -> bool:
    try:
        from winrt.windows.media.ocr import OcrEngine
        return OcrEngine.try_create_from_user_profile_languages() is not None
    except Exception:
        return False


async def _recognize_async(png: bytes):
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapDecoder, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise EnvironmentError("Windows has no OCR language installed. Add one in Settings › Time & language › Language.")
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(png)
    await writer.store_async()
    await writer.flush_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    bitmap = SoftwareBitmap.convert(bitmap, BitmapPixelFormat.BGRA8, BitmapAlphaMode.PREMULTIPLIED)
    result = await engine.recognize_async(bitmap)
    lines = []
    for line in result.lines:
        words = [(w.text, w.bounding_rect.x, w.bounding_rect.y, w.bounding_rect.width, w.bounding_rect.height)
                 for w in line.words]
        lines.append({"text": line.text, "words": words})
    return lines


def recognize(img: Image.Image) -> tuple[list, float]:
    """OCR a PIL image. Returns (lines, scale) where scale maps OCR coords back to the image."""
    from winrt.windows.media.ocr import OcrEngine
    limit = OcrEngine.max_image_dimension
    scale = 1.0
    if max(img.size) > limit:
        scale = limit / max(img.size)
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return asyncio.run(_recognize_async(buf.getvalue())), scale


def _pages(src: str):
    """Yield (PIL image, page size in points or None) for every page/image in the source."""
    if src.lower().endswith(".pdf"):
        with fitz.open(src) as doc:
            for page in doc:
                pix = page.get_pixmap(dpi=RENDER_DPI, alpha=False)
                yield Image.open(io.BytesIO(pix.tobytes("png"))), (page.rect.width, page.rect.height)
    else:
        yield ImageProcessor.open_image(src), None


def ocr_to_text(src: str, work: str, set_progress=lambda f: None) -> str:
    chunks = []
    pages = list(_pages(src))
    for i, (img, _) in enumerate(pages):
        lines, _ = recognize(img)
        text = "\n".join(l["text"] for l in lines)
        chunks.append(text if len(pages) == 1 else f"--- Page {i + 1} ---\n{text}")
        set_progress((i + 1) / len(pages))
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + "_text.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n\n".join(chunks).strip() + "\n")
    return out


def ocr_to_pdf(src: str, work: str, set_progress=lambda f: None) -> str:
    """Searchable PDF: each page is the original image with invisible text placed over the words."""
    out_doc = fitz.open()
    pages = list(_pages(src))
    for i, (img, size) in enumerate(pages):
        lines, scale = recognize(img)
        if size is None:  # an image: page size from pixels at 96 dpi-ish
            size = (img.width * 72 / 96, img.height * 72 / 96)
        page = out_doc.new_page(width=size[0], height=size[1])
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=85)
        page.insert_image(page.rect, stream=buf.getvalue())
        k = size[0] / (img.width * scale)  # OCR pixels -> PDF points
        for line in lines:
            for text, x, y, w, h in line["words"]:
                fontsize = max(1.0, h * k * 0.9)
                width = fitz.get_text_length(text, fontname="helv", fontsize=fontsize) or 1
                # Stretch the invisible word so selecting it covers the visible word
                morph = (fitz.Point(x * k, (y + h) * k), fitz.Matrix(w * k / width, 1))
                page.insert_text(fitz.Point(x * k, (y + h) * k - h * k * 0.15), text, fontsize=fontsize,
                                 fontname="helv", render_mode=3, morph=morph)
        set_progress((i + 1) / len(pages))
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + "_searchable.pdf")
    out_doc.save(out, garbage=3, deflate=True)
    out_doc.close()
    return out
