import os
import shutil
import fitz # PyMuPDF

class PDFProcessor:
    @staticmethod
    def convert_pdf_to_images(file_path: str, output_format: str = 'png') -> list[str]:
        """
        Convert PDF pages to images.
        """
        doc = fitz.open(file_path)
        output_paths = []
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        output_dir = os.path.dirname(file_path)

        for i in range(len(doc)):
            page = doc.load_page(i)
            pix = page.get_pixmap()
            output_name = f"{base_name}_page_{i+1}.{output_format}"
            output_path = os.path.join(output_dir, output_name)
            pix.save(output_path)
            output_paths.append(output_path)
        
        return output_paths

    @staticmethod
    def compress_pdf(file_path: str, level: str = 'medium') -> str:
        """
        Compress PDF.
        Level: low (less compression), medium, high (max compression)
        Recompresses embedded images as JPEG (downsampling them for medium/high),
        then removes unused/duplicate objects and deflates streams.
        The output is never larger than the input.
        """
        # (dpi_target, jpeg_quality) per level; None = leave images alone
        image_settings = {
            'low': None,
            'medium': (150, 75),
            'high': (96, 50),
        }.get(level, (150, 75))

        base, ext = os.path.splitext(file_path)
        output_path = f"{base}_compressed{ext}"

        with fitz.open(file_path) as doc:
            if image_settings:
                target, quality = image_settings
                # 1) Downsample images above the target DPI and save them as JPEG
                doc.rewrite_images(dpi_threshold=target + 1, dpi_target=target, quality=quality)
                # 2) Re-encode remaining lossless images (PNG-style) as JPEG; images that
                #    are already JPEG (including those from step 1) are left alone
                doc.rewrite_images(quality=quality, lossy=False)
            doc.save(output_path, garbage=4, deflate=True, deflate_images=True,
                     deflate_fonts=True, clean=True)

        # Compression can't always win (e.g. already-optimised files): keep the original then
        if os.path.getsize(output_path) >= os.path.getsize(file_path):
            shutil.copyfile(file_path, output_path)
        return output_path

    @staticmethod
    def convert_images_to_pdf(image_paths: list[str], output_path: str):
        """
        Convert list of images to a single PDF.
        """
        doc = fitz.open()
        for img_path in image_paths:
            img = fitz.open(img_path)
            rect = img[0].rect
            pdfbytes = img.convert_to_pdf()
            img.close()
            imgPDF = fitz.open("pdf", pdfbytes)
            page = doc.new_page(width=rect.width, height=rect.height)
            page.show_pdf_page(rect, imgPDF, 0)
        
        doc.save(output_path)
        return output_path
