"""Subtitles (SRT <-> VTT), SQLite export, TSV, multi-sheet Excel, Markdown -> HTML."""
import csv
import json
import os
import re
import sqlite3
import zipfile

import openpyxl

_TS = re.compile(r"(\d{1,2}:)?(\d{2}):(\d{2})[.,](\d{3})")


def _read_text(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def _stem(src):
    return os.path.splitext(os.path.basename(src))[0]


# ---------------------------------------------------------------- subtitles
def srt_to_vtt(src: str, work: str) -> str:
    text = _read_text(src).replace("\r\n", "\n")
    body = re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", text)
    out = os.path.join(work, _stem(src) + ".vtt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("WEBVTT\n\n" + body.strip() + "\n")
    return out


def vtt_to_srt(src: str, work: str) -> str:
    text = _read_text(src).replace("\r\n", "\n")
    blocks = [b for b in re.split(r"\n\s*\n", text) if "-->" in b]
    out_blocks = []
    for n, block in enumerate(blocks, 1):
        lines = block.strip().split("\n")
        while lines and "-->" not in lines[0]:
            lines.pop(0)  # cue identifiers / NOTE lines
        if not lines:
            continue
        start, _, rest = lines[0].partition("-->")
        end = rest.strip().split(" ")[0]  # drop VTT cue settings

        def fix(ts):
            ts = ts.strip().replace(".", ",")
            return ts if ts.count(":") == 2 else "00:" + ts
        out_blocks.append(f"{n}\n{fix(start)} --> {fix(end)}\n" + "\n".join(re.sub(r"<[^>]+>", "", l) for l in lines[1:]))
    out = os.path.join(work, _stem(src) + ".srt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n\n".join(out_blocks) + "\n")
    return out


# ---------------------------------------------------------------- tables
def delimited(src: str, work: str, to: str) -> str:
    """CSV <-> TSV."""
    text = _read_text(src)
    dialect_in = "excel-tab" if src.lower().endswith((".tsv", ".tab")) else "excel"
    rows = list(csv.reader(text.splitlines(), dialect=dialect_in))
    out = os.path.join(work, _stem(src) + (".tsv" if to == "tsv" else ".csv"))
    with open(out, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, dialect="excel-tab" if to == "tsv" else "excel").writerows(rows)
    return out


def sqlite_export(src: str, work: str, fmt: str = "xlsx") -> str:
    con = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        if not tables:
            raise ValueError("This database has no tables.")
        if fmt == "xlsx":
            wb = openpyxl.Workbook()
            wb.remove(wb.active)
            for t in tables:
                ws = wb.create_sheet(re.sub(r"[\[\]\*\?/\\:]", "_", t)[:31])
                cur = con.execute(f'SELECT * FROM "{t}"')
                ws.append([d[0] for d in cur.description])
                for i, row in enumerate(cur):
                    if i >= 1_048_575:
                        break  # Excel's row limit
                    ws.append([v if not isinstance(v, bytes) else f"<{len(v)} bytes>" for v in row])
            out = os.path.join(work, _stem(src) + ".xlsx")
            wb.save(out)
            return out
        csvs = []
        for t in tables:
            path = os.path.join(work, f"{_stem(src)}_{re.sub(r'[^A-Za-z0-9_-]', '_', t)}.csv")
            cur = con.execute(f'SELECT * FROM "{t}"')
            with open(path, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow([d[0] for d in cur.description])
                w.writerows([[v if not isinstance(v, bytes) else f"<{len(v)} bytes>" for v in r] for r in cur])
            csvs.append(path)
        if len(csvs) == 1:
            return csvs[0]
        out = os.path.join(work, _stem(src) + "_tables.zip")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in csvs:
                z.write(p, os.path.basename(p))
        return out
    finally:
        con.close()


def excel_all_sheets_csv(src: str, work: str) -> str:
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    paths = []
    for ws in wb.worksheets:
        path = os.path.join(work, f"{_stem(src)}_{re.sub(r'[^A-Za-z0-9_-]', '_', ws.title)}.csv")
        with open(path, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(ws.iter_rows(values_only=True))
        paths.append(path)
    if len(paths) == 1:
        return paths[0]
    out = os.path.join(work, _stem(src) + "_sheets.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            z.write(p, os.path.basename(p))
    return out


def excel_all_sheets_json(src: str, work: str) -> str:
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    data = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            data[ws.title] = []
            continue
        header = [str(h) if h is not None else f"column_{i + 1}" for i, h in enumerate(rows[0])]
        data[ws.title] = [dict(zip(header, r)) for r in rows[1:]]
    out = os.path.join(work, _stem(src) + ".json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str, ensure_ascii=False)
    return out


def markdown_to_html(src: str, work: str) -> str:
    import markdown
    body = markdown.markdown(_read_text(src), extensions=["extra", "tables", "toc"])
    out = os.path.join(work, _stem(src) + ".html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"<!doctype html><meta charset='utf-8'><title>{_stem(src)}</title>"
                "<style>body{font:16px/1.6 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem}"
                "pre,code{background:#f4f4f4;border-radius:4px}pre{padding:1rem;overflow:auto}"
                "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.3rem .6rem}</style>" + body)
    return out
