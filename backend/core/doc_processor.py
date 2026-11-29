import os
import subprocess
import shutil
import sys
import platform
from docx2pdf import convert
from docx import Document
from docx.shared import Inches
import zipfile

class DocProcessor:
    @staticmethod
    def get_soffice_path():
        """Path to LibreOffice's soffice, or None if it isn't installed."""
        found = shutil.which("soffice")
        if found:
            return found
        for p in (r"C:\Program Files\LibreOffice\program\soffice.exe",
                  r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
            if os.path.exists(p):
                return p
        return None

    @staticmethod
    def word_available() -> bool:
        """True if Microsoft Word is installed (docx2pdf drives it through COM)."""
        if platform.system() != "Windows":
            return platform.system() == "Darwin" and os.path.exists("/Applications/Microsoft Word.app")
        try:
            import winreg
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Word.Application\CLSID"))
            return True
        except OSError:
            return False

    @staticmethod
    def convert_document(file_path: str, target_format: str, output_dir: str) -> str:
        """
        Convert document to target format.
        Supported: DOCX -> PDF, using Microsoft Word if installed, otherwise LibreOffice.
        """
        filename = os.path.basename(file_path)
        name, ext = os.path.splitext(filename)
        output_path = os.path.join(output_dir, f"{name}.{target_format}")

        if ext.lower() == '.docx' and target_format.lower() == 'pdf':
            if DocProcessor.word_available():
                convert(file_path, output_path)
                return output_path
            soffice = DocProcessor.get_soffice_path()
            if not soffice:
                raise EnvironmentError("Converting Word files needs Microsoft Word or LibreOffice installed.")
            subprocess.run([soffice, '--headless', '--convert-to', 'pdf', '--outdir', output_dir, file_path],
                           check=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
            return output_path
            
        raise ValueError(f"Unsupported conversion: {ext} to {target_format}")

    @staticmethod
    def create_docx_from_image(image_path: str, output_dir: str) -> str:
        """
        Create a DOCX file containing the image.
        """
        filename = os.path.basename(image_path)
        name, _ = os.path.splitext(filename)
        output_path = os.path.join(output_dir, f"{name}.docx")
        
        doc = Document()
        # Add image, fitting to page width roughly (6 inches is safe margin)
        doc.add_picture(image_path, width=Inches(6))
        doc.save(output_path)
        
        return output_path

    @staticmethod
    def extract_images_from_docx(docx_path: str, output_dir: str) -> list[str]:
        """
        Extract all images from a DOCX file (unzipping it).
        """
        image_paths = []
        name = os.path.splitext(os.path.basename(docx_path))[0]
        
        with zipfile.ZipFile(docx_path, 'r') as zip_ref:
            for file in zip_ref.namelist():
                if file.startswith('word/media/'):
                    # Extract to output dir
                    source = zip_ref.open(file)
                    target_name = f"{name}_{os.path.basename(file)}"
                    target_path = os.path.join(output_dir, target_name)
                    
                    with open(target_path, "wb") as f:
                        shutil.copyfileobj(source, f)
                    
                    image_paths.append(target_path)
                    
        return image_paths
