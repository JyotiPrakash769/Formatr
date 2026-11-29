"""Small PNG previews of images and documents, for result thumbnails and before/after views."""
import io
import os

import fitz  # PyMuPDF
from PIL import Image

from backend.core.image_processor import ImageProcessor

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico", ".heic", ".heif", ".svg"}
DOC_EXT = {".pdf", ".xps", ".epub"}


def can_preview(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in IMAGE_EXT | DOC_EXT


def render_png(path: str, max_side: int = 720) -> bytes:
    """First page (documents) or first frame (images) as PNG, longest side <= max_side."""
    ext = os.path.splitext(path)[1].lower()
    if ext in DOC_EXT:
        with fitz.open(path) as doc:
            page = doc[0]
            zoom = min(4.0, max_side / max(page.rect.width, page.rect.height))
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            return pix.tobytes("png")
    if ext in IMAGE_EXT:
        img = ImageProcessor.open_image(path)
        if getattr(img, "n_frames", 1) > 1:
            img.seek(0)
        img = img.convert("RGBA") if img.mode in ("P", "LA", "RGBA") else img.convert("RGB")
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return buf.getvalue()
    raise ValueError("No preview for this file type")
