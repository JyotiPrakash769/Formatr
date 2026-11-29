import os
import io
from PIL import Image
import fitz  # PyMuPDF, used to rasterize SVG

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()  # lets Image.open read HEIC/HEIF
except ImportError:
    pass

RAW_EXT = {'.cr2', '.cr3', '.nef', '.arw', '.dng', '.orf', '.rw2', '.raf', '.pef', '.srw'}


class ImageProcessor:
    SUPPORTED_FORMATS = ['PNG', 'JPEG', 'JPG', 'WEBP', 'BMP', 'TIFF', 'GIF', 'ICO', 'AVIF']

    @staticmethod
    def open_image(file_path: str) -> Image.Image:
        """Open any supported image (SVG, camera RAW, PSD, HEIC, AVIF...) as a fully loaded PIL image."""
        lower = file_path.lower()
        if lower.endswith('.svg'):
            with fitz.open(file_path) as doc:
                pix = doc[0].get_pixmap(alpha=True)
                return Image.open(io.BytesIO(pix.tobytes("png"))).copy()
        if os.path.splitext(lower)[1] in RAW_EXT:
            import rawpy  # camera RAW via LibRaw, developed with the camera's white balance
            with rawpy.imread(file_path) as raw:
                rgb = raw.postprocess(use_camera_wb=True, output_bps=8)
            return Image.fromarray(rgb)
        with Image.open(file_path) as img:
            img.load()  # PSD: Pillow reads the flattened composite image
            out = img.copy()
        try:
            from PIL import ImageOps
            out = ImageOps.exif_transpose(out)  # phone photos: apply the rotation flag
        except Exception:
            pass
        return out

    @staticmethod
    def strip_metadata(file_path: str, output_dir: str) -> str:
        """Save a copy without EXIF/GPS/camera data (rotation is applied first, colour profile kept)."""
        name, ext = os.path.splitext(os.path.basename(file_path))
        img = ImageProcessor.open_image(file_path)
        fmt = (ext.lstrip('.').upper() or 'PNG').replace('JPG', 'JPEG')
        if fmt not in ('JPEG', 'PNG', 'WEBP', 'TIFF', 'BMP', 'GIF', 'AVIF'):
            fmt, ext = 'JPEG', '.jpg'
        if fmt == 'JPEG':
            img = ImageProcessor.to_rgb(img)
        out = os.path.join(output_dir, f"{name}_clean{ext}")
        img.info.pop('exif', None)
        kwargs = {'quality': 95} if fmt in ('JPEG', 'WEBP', 'AVIF') else {}
        icc = img.info.get('icc_profile')
        if icc:
            kwargs['icc_profile'] = icc
        img.save(out, fmt, exif=b'', **kwargs)
        return out

    @staticmethod
    def to_rgb(img: Image.Image) -> Image.Image:
        """Flatten transparency onto white so the image can be saved as JPEG."""
        if img.mode == 'P' and 'transparency' in img.info:
            img = img.convert('RGBA')
        if img.mode in ('RGBA', 'LA'):
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1])
            return background
        return img.convert('RGB')

    @staticmethod
    def convert_image(file_path: str, target_format: str, output_dir: str = None) -> str:
        """
        Convert an image to a specific format.
        """
        if target_format.upper() not in ImageProcessor.SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format: {target_format}")

        filename = os.path.basename(file_path)
        name, ext = os.path.splitext(filename)

        if output_dir is None:
            output_dir = os.path.dirname(file_path)

        output_path = os.path.join(output_dir, f"{name}.{target_format.lower()}")

        # Handles SVG, HEIC, TIFF and the standard formats
        img = ImageProcessor.open_image(file_path)
        fmt = target_format.upper()
        if fmt in ["JPG", "JPEG", "BMP"]:
            img = ImageProcessor.to_rgb(img)
        if fmt == "ICO":
            # Windows icons max out at 256x256; include the standard sizes that fit
            img = img.convert("RGBA")
            sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256) if s <= max(img.size)]
            img.save(output_path, sizes=sizes or [(16, 16)])
        else:
            img.save(output_path)

        return output_path

    @staticmethod
    def resize_image(file_path: str, width: int = None, height: int = None, percentage: int = None) -> str:
        """
        Resize image by fixed width/height or percentage.
        """
        img = Image.open(file_path)
        original_width, original_height = img.size
        
        new_width, new_height = original_width, original_height

        if percentage:
            scale = percentage / 100
            new_width = int(original_width * scale)
            new_height = int(original_height * scale)
        elif width and height:
            new_width = width
            new_height = height
        elif width:
            ratio = width / original_width
            new_width = width
            new_height = int(original_height * ratio)
        elif height:
            ratio = height / original_height
            new_height = height
            new_width = int(original_width * ratio)
            
        resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        output_path = file_path # Overwrite or new? Let's assume overwrite for "processing" unless specified otherwise.
        # Ideally, we should create a new file or add a suffix. Let's add suffix.
        base, ext = os.path.splitext(file_path)
        output_path = f"{base}_resized{ext}"
        
        resized_img.save(output_path)
        return output_path

    @staticmethod
    def compress_image(file_path: str, target_size_kb: int) -> str:
        """
        Compress image to target size in KB.
        """
        name = os.path.splitext(os.path.basename(file_path))[0]
        output_path = os.path.join(os.path.dirname(file_path), f"compressed_{name}.jpg")
        target_bytes = target_size_kb * 1024

        img = ImageProcessor.to_rgb(ImageProcessor.open_image(file_path))

        def encode(image, quality):
            buf = io.BytesIO()
            image.save(buf, "JPEG", optimize=True, quality=quality)
            return buf.getvalue()

        def best_fit(image):
            """Highest quality (10-95) that fits the target, or None if none fits."""
            lo, hi, best = 10, 95, None
            while lo <= hi:
                quality = (lo + hi) // 2
                data = encode(image, quality)
                if len(data) <= target_bytes:
                    best, lo = data, quality + 1
                else:
                    hi = quality - 1
            return best

        result = best_fit(img)
        # Lowering quality alone wasn't enough: shrink the dimensions until it fits.
        while result is None and min(img.size) > 16:
            img = img.resize(
                (max(1, int(img.width * 0.8)), max(1, int(img.height * 0.8))),
                Image.Resampling.LANCZOS,
            )
            result = best_fit(img)
        if result is None:
            result = encode(img, 10)  # target is unreachable; return the smallest we can make

        with open(output_path, "wb") as f:
            f.write(result)
        return output_path
