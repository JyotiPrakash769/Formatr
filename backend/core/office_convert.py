"""Office documents -> PDF (and PDF -> Word) using Microsoft Office when installed,
otherwise LibreOffice. Office runs invisibly through COM and is always closed again."""
import os
import platform
import shutil
import subprocess
import sys
import threading

WORD_EXT = {".docx", ".doc", ".rtf", ".odt", ".txt", ".docm", ".dotx", ".wpd"}
EXCEL_EXT = {".xlsx", ".xls", ".xlsm", ".ods", ".csv"}
POWERPOINT_EXT = {".pptx", ".ppt", ".pptm", ".odp", ".ppsx", ".pps"}
OFFICE_EXT = WORD_EXT | EXCEL_EXT | POWERPOINT_EXT

_com_lock = threading.Lock()  # Office COM servers don't like parallel automation
_WORD_OPTIONS = r"Software\Microsoft\Office\16.0\Word\Options"
_IMAGES = {"Word.Application": "WINWORD.EXE", "Excel.Application": "EXCEL.EXE", "PowerPoint.Application": "POWERPNT.EXE"}


def word_pdf_prompt_disabled() -> bool:
    """Word asks "Word will now convert your PDF..." before opening a PDF; hidden, that prompt
    would hang. FORMATR only uses Word for PDF -> Word when that prompt is switched off."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _WORD_OPTIONS) as k:
            return winreg.QueryValueEx(k, "DisableConvertPdfWarning")[0] == 1
    except OSError:
        return False


def set_word_pdf_prompt(disabled: bool):
    """Turn Word's PDF-conversion prompt off/on (the user's choice in FORMATR Settings)."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _WORD_OPTIONS) as k:
        if disabled:
            winreg.SetValueEx(k, "DisableConvertPdfWarning", 0, winreg.REG_DWORD, 1)
        else:
            try:
                winreg.DeleteValue(k, "DisableConvertPdfWarning")
            except OSError:
                pass


def _pids(image: str) -> set:
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/FO", "CSV", "/NH"], capture_output=True,
                             text=True, creationflags=subprocess.CREATE_NO_WINDOW).stdout
        return {int(line.split('","')[1]) for line in out.splitlines() if line.startswith('"') and '","' in line}
    except Exception:
        return set()


def _with_office(prog_id: str, work, timeout: float = 180):
    """Run work(app) against a private, invisible Office instance. If it doesn't finish in time
    (e.g. Office is waiting on a hidden prompt), close only the instance FORMATR started."""
    image = _IMAGES[prog_id]
    result, error = {}, {}

    def target():
        import pythoncom
        before = _pids(image)
        app = None
        try:
            app = _com(prog_id)
            result["pids"] = _pids(image) - before
            result["value"] = work(app)
        except Exception as e:
            error["e"] = e
        finally:
            try:
                if app is not None:
                    app.Quit()
            except Exception:
                pass
            pythoncom.CoUninitialize()

    with _com_lock:
        t = threading.Thread(target=target, daemon=True)
        t.start()
        t.join(timeout)
        if t.is_alive():
            for pid in result.get("pids", set()):
                subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            raise TimeoutError("Microsoft Office didn't respond, so FORMATR closed it.")
    if "e" in error:
        raise error["e"]
    return result.get("value")


def _app_installed(prog_id: str) -> bool:
    if platform.system() != "Windows":
        return False
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"{prog_id}\CLSID"))
        return True
    except OSError:
        return False


def capabilities() -> dict:
    from backend.core.doc_processor import DocProcessor
    return {
        "word": _app_installed("Word.Application"),
        "excel": _app_installed("Excel.Application"),
        "powerpoint": _app_installed("PowerPoint.Application"),
        "libreoffice": DocProcessor.get_soffice_path() is not None,
    }


def _com(prog_id: str):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    app = win32com.client.DispatchEx(prog_id)   # own instance, never the user's open Office window
    try:
        app.DisplayAlerts = 0
    except Exception:
        pass
    return app


def _soffice(src: str, work: str, target: str = "pdf") -> str:
    from backend.core.doc_processor import DocProcessor
    soffice = DocProcessor.get_soffice_path()
    if not soffice:
        raise EnvironmentError("This needs Microsoft Office or LibreOffice installed.")
    subprocess.run([soffice, "--headless", "--convert-to", target, "--outdir", work, src], check=True,
                   capture_output=True, timeout=600,
                   creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + "." + target.split(":")[0])
    if not os.path.exists(out):
        raise RuntimeError("LibreOffice didn't produce a file.")
    return out


def to_pdf(src: str, work: str) -> str:
    ext = os.path.splitext(src)[1].lower()
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + ".pdf")
    src_abs, out_abs = os.path.abspath(src), os.path.abspath(out)
    caps = capabilities()

    def word(app):
        doc = app.Documents.Open(src_abs, ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False)
        doc.ExportAsFixedFormat(out_abs, 17)          # wdExportFormatPDF
        doc.Close(False)

    def excel(app):
        book = app.Workbooks.Open(src_abs, ReadOnly=True, AddToMru=False)
        book.ExportAsFixedFormat(0, out_abs)          # xlTypePDF, all sheets
        book.Close(False)

    def powerpoint(app):
        pres = app.Presentations.Open(src_abs, ReadOnly=True, Untitled=False, WithWindow=False)
        pres.SaveAs(out_abs, 32)                      # ppSaveAsPDF
        pres.Close()

    try:
        if ext in WORD_EXT and caps["word"]:
            _with_office("Word.Application", word)
            return out
        if ext in EXCEL_EXT and caps["excel"]:
            _with_office("Excel.Application", excel)
            return out
        if ext in POWERPOINT_EXT and caps["powerpoint"]:
            _with_office("PowerPoint.Application", powerpoint)
            return out
    except Exception as e:
        if not caps["libreoffice"]:
            raise RuntimeError(f"Microsoft Office couldn't convert this file: {e}")
    return _soffice(src, work, "pdf")


def pdf_to_docx(src: str, work: str) -> str:
    """Word's own PDF reflow when Word is installed; otherwise a basic text + images DOCX."""
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + ".docx")
    if capabilities()["word"] and word_pdf_prompt_disabled():
        def reflow(app):
            doc = app.Documents.Open(os.path.abspath(src), ConfirmConversions=False, ReadOnly=True,
                                     AddToRecentFiles=False)
            doc.SaveAs2(os.path.abspath(out), 16)       # wdFormatDocumentDefault (.docx)
            doc.Close(False)
        try:
            _with_office("Word.Application", reflow, timeout=120)
            if os.path.exists(out):
                return out
        except Exception:
            pass
    from backend.core.pdf_tools import to_docx_basic
    return to_docx_basic(src, work)


def docx_to_text(src: str, work: str) -> str:
    from docx import Document
    doc = Document(src)
    text = "\n".join(p.text for p in doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            text += "\n" + "\t".join(cell.text for cell in row.cells)
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + ".txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    return out
