"""PDF toolkit on PyMuPDF: merge, split, rotate, reorder/delete pages, page numbers,
watermark, password protect/unlock, text extraction and PDF -> Word."""
import os
import re

import fitz  # PyMuPDF

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}


def parse_pages(spec: str, count: int) -> list[int]:
    """'1-3, 5, 8-' / 'all' / 'odd' / 'even' / 'last' -> 0-based page indexes (order kept)."""
    spec = (spec or "all").strip().lower()
    if spec in ("", "all"):
        return list(range(count))
    if spec == "odd":
        return list(range(0, count, 2))
    if spec == "even":
        return list(range(1, count, 2))
    pages = []
    for part in re.split(r"[,\s]+", spec):
        if not part:
            continue
        part = part.replace("last", str(count))
        m = re.fullmatch(r"(\d*)-(\d*)", part)
        if m:
            a = int(m.group(1) or 1)
            b = int(m.group(2) or count)
            step = 1 if b >= a else -1
            pages.extend(range(a - 1, b - 1 + step, step))
        elif part.isdigit():
            pages.append(int(part) - 1)
        else:
            raise ValueError(f"“{part}” isn't a page range. Use e.g. 1-3, 5, 8-")
    bad = [p + 1 for p in pages if p < 0 or p >= count]
    if bad:
        raise ValueError(f"Page {bad[0]} doesn't exist; this PDF has {count} page{'s' if count != 1 else ''}.")
    return pages


def _out(work: str, src: str, suffix: str, ext: str = ".pdf") -> str:
    return os.path.join(work, os.path.splitext(os.path.basename(src))[0] + suffix + ext)


def _open(path: str, password: str = None) -> fitz.Document:
    doc = fitz.open(path)
    if doc.needs_pass:
        if not password or not doc.authenticate(password):
            doc.close()
            raise ValueError("This PDF is password-protected. Unlock it first with the right password.")
    return doc


def merge(paths: list[str], work: str, name: str = "merged") -> str:
    """Combine PDFs (and images, each as a page) in the given order."""
    if len(paths) < 2:
        raise ValueError("Choose at least two files to merge.")
    out = fitz.open()
    for p in paths:
        if os.path.splitext(p)[1].lower() in IMAGE_EXT:
            with fitz.open(p) as img:
                out.insert_pdf(fitz.open("pdf", img.convert_to_pdf()))
        else:
            with _open(p) as doc:
                out.insert_pdf(doc)
    path = os.path.join(work, f"{name or 'merged'}.pdf")
    out.save(path, garbage=3, deflate=True)
    out.close()
    return path


def split(src: str, work: str, mode: str = "every", ranges: str = "") -> list[str]:
    outs = []
    stem = os.path.splitext(os.path.basename(src))[0]
    with _open(src) as doc:
        if mode == "every":
            groups = [[i] for i in range(doc.page_count)]
        else:
            groups = [parse_pages(chunk, doc.page_count) for chunk in re.split(r"[;|]", ranges or "") if chunk.strip()]
            if not groups:
                raise ValueError("Enter page ranges, separated by ; e.g. 1-3; 4-6; 7-")
        for n, pages in enumerate(groups, 1):
            part = fitz.open()
            for p in pages:
                part.insert_pdf(doc, from_page=p, to_page=p)
            label = f"page_{pages[0] + 1}" if len(pages) == 1 else f"part_{n}"
            path = os.path.join(work, f"{stem}_{label}.pdf")
            part.save(path, garbage=3, deflate=True)
            part.close()
            outs.append(path)
    return outs


def rotate(src: str, work: str, angle: int, pages: str = "all") -> str:
    with _open(src) as doc:
        for p in parse_pages(pages, doc.page_count):
            page = doc[p]
            page.set_rotation((page.rotation + int(angle)) % 360)
        out = _out(work, src, "_rotated")
        doc.save(out, garbage=3, deflate=True)
    return out


def select_pages(src: str, work: str, pages: str) -> str:
    """Keep only these pages, in this order (reorder and delete in one step)."""
    with _open(src) as doc:
        order = parse_pages(pages, doc.page_count)
        if not order:
            raise ValueError("Enter the pages to keep, e.g. 3, 1-2, 5-")
        doc.select(order)
        out = _out(work, src, "_pages")
        doc.save(out, garbage=3, deflate=True)
    return out


def add_page_numbers(src: str, work: str, position: str = "bottom-center", start: int = 1, fmt: str = "{n}") -> str:
    with _open(src) as doc:
        total = doc.page_count
        for i, page in enumerate(doc):
            text = fmt.replace("{n}", str(i + start)).replace("{total}", str(total + start - 1))
            r = page.rect
            size = 10
            width = fitz.get_text_length(text, fontname="helv", fontsize=size)
            margin = 28
            vertical, horizontal = (position.split("-") + ["center"])[:2]
            x = {"left": margin, "center": (r.width - width) / 2, "right": r.width - margin - width}[horizontal]
            y = r.height - margin + size / 2 if vertical == "bottom" else margin
            page.insert_text(fitz.Point(x, y), text, fontsize=size, fontname="helv", color=(0.25, 0.25, 0.25))
        out = _out(work, src, "_numbered")
        doc.save(out, garbage=3, deflate=True)
    return out


def watermark(src: str, work: str, text: str, opacity: float = 0.15, diagonal: bool = True) -> str:
    if not (text or "").strip():
        raise ValueError("Enter the watermark text.")
    with _open(src) as doc:
        for page in doc:
            r = page.rect
            size = max(24, min(r.width, r.height) / max(6, len(text) * 0.55))
            # Big, light text across the middle of every page
            page.insert_textbox(
                fitz.Rect(0, r.height / 2 - size, r.width, r.height / 2 + size), text,
                fontsize=size, fontname="helv", color=(0.5, 0.5, 0.5), align=fitz.TEXT_ALIGN_CENTER,
                fill_opacity=float(opacity), stroke_opacity=float(opacity),
                morph=(fitz.Point(r.width / 2, r.height / 2), fitz.Matrix(-45 if diagonal else 0)),
                overlay=True,
            )
        out = _out(work, src, "_watermarked")
        doc.save(out, garbage=3, deflate=True)
    return out


def protect(src: str, work: str, password: str) -> str:
    if len(password or "") < 4:
        raise ValueError("Use a password of at least 4 characters.")
    with _open(src) as doc:
        out = _out(work, src, "_protected")
        doc.save(out, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password,
                 permissions=int(fitz.PDF_PERM_PRINT | fitz.PDF_PERM_COPY | fitz.PDF_PERM_ACCESSIBILITY),
                 garbage=3, deflate=True)
    return out


def unlock(src: str, work: str, password: str) -> str:
    doc = fitz.open(src)
    try:
        if doc.needs_pass and not doc.authenticate(password or ""):
            raise ValueError("That password is wrong.")
        out = _out(work, src, "_unlocked")
        doc.save(out, encryption=fitz.PDF_ENCRYPT_NONE, garbage=3, deflate=True)
    finally:
        doc.close()
    return out


def has_text(src: str) -> bool:
    with _open(src) as doc:
        return any(page.get_text().strip() for page in doc)


def to_text(src: str, work: str) -> str:
    with _open(src) as doc:
        text = "\n\n".join(f"--- Page {i + 1} ---\n{page.get_text().strip()}" for i, page in enumerate(doc))
    out = _out(work, src, "", ".txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    return out


def to_docx_basic(src: str, work: str) -> str:
    """Fallback PDF -> Word without Microsoft Word: text paragraphs, page breaks and images."""
    from docx import Document
    from docx.shared import Inches
    document = Document()
    with _open(src) as doc:
        for i, page in enumerate(doc):
            if i:
                document.add_page_break()
            for block in page.get_text("dict")["blocks"]:
                if block["type"] == 0:
                    text = " ".join("".join(span["text"] for span in line["spans"]) for line in block["lines"]).strip()
                    if text:
                        document.add_paragraph(text)
                elif block["type"] == 1 and block.get("image"):
                    img = os.path.join(work, f"img_{i}_{len(os.listdir(work))}.{block.get('ext', 'png')}")
                    with open(img, "wb") as f:
                        f.write(block["image"])
                    try:
                        width = min(6.0, (block["bbox"][2] - block["bbox"][0]) / 72)
                        document.add_picture(img, width=Inches(max(0.5, width)))
                    except Exception:
                        pass
    out = _out(work, src, "", ".docx")
    document.save(out)
    return out


def ebook_to_pdf(src: str, work: str) -> str:
    """EPUB, MOBI, FB2, CBZ, XPS (and SVG) -> PDF, using PyMuPDF's document readers."""
    with fitz.open(src) as doc:
        pdf = fitz.open("pdf", doc.convert_to_pdf())
    out = _out(work, src, "")
    pdf.save(out, garbage=3, deflate=True)
    pdf.close()
    return out


def text_to_pdf(src: str, work: str) -> str:
    with open(src, "r", encoding="utf-8", errors="replace") as f:
        text = f.read().replace("\t", "    ")
    import textwrap
    width, height = fitz.paper_size("a4")
    margin, size, leading = 56, 10, 12.5
    cols = int((width - 2 * margin) / (size * 0.6))          # Courier is 0.6 em wide
    rows = int((height - 2 * margin) / leading)
    wrapped = []
    for line in text.splitlines() or [""]:
        wrapped.extend(textwrap.wrap(line, cols, replace_whitespace=False, drop_whitespace=False) or [""])
    doc = fitz.open()
    for i in range(0, len(wrapped), rows):
        page = doc.new_page(width=width, height=height)
        y = margin + size
        for line in wrapped[i:i + rows]:
            page.insert_text(fitz.Point(margin, y), line, fontsize=size, fontname="cour")
            y += leading
    out = _out(work, src, "")
    doc.save(out, garbage=3, deflate=True)
    doc.close()
    return out
