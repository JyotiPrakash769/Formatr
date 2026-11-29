"""End-to-end tests: start the real server and call it over HTTP, like the app does.

Run:  python -m unittest discover -s tests -t .
Settings and output go to a temporary folder, so this never touches your real files.
"""
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Isolate settings + output BEFORE the backend is imported
_TMP = tempfile.mkdtemp(prefix="formatr_test_")
OUT = os.path.join(_TMP, "output")
os.environ["APPDATA"] = os.path.join(_TMP, "appdata")
os.makedirs(os.path.join(os.environ["APPDATA"], "FORMATR"), exist_ok=True)
with open(os.path.join(os.environ["APPDATA"], "FORMATR", "config.json"), "w") as f:
    json.dump({"output_dir": OUT}, f)

import requests  # noqa: E402
import uvicorn  # noqa: E402
from PIL import Image  # noqa: E402

from backend import api as api_module  # noqa: E402
from backend.main import app  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None  # av_processor puts a bundled one on PATH


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PORT = _free_port()
BASE = f"http://127.0.0.1:{PORT}"
H = {"X-Formatr": "1"}


def setUpModule():
    config = uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="error")
    server = uvicorn.Server(config)
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        try:
            requests.get(BASE + "/api/status", timeout=0.5)
            return
        except requests.ConnectionError:
            time.sleep(0.1)
    raise RuntimeError("server did not start")


# Cleaned up when the whole test run ends (other test modules share this server and folder)
import atexit  # noqa: E402
atexit.register(shutil.rmtree, _TMP, True)


def png_bytes(w=400, h=300, mode="RGB", noisy=False):
    img = Image.effect_noise((w, h), 60).convert(mode) if noisy else Image.new(mode, (w, h), (30, 120, 220))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def read(path):
    with open(path, "rb") as f:
        return f.read()


def post(path, filename, data, **form):
    return requests.post(BASE + "/api" + path, files={"file": (filename, data)}, data=form, headers=H, timeout=120)


class SecurityTests(unittest.TestCase):
    def test_post_without_header_is_refused(self):
        r = requests.post(BASE + "/api/convert/csv-to-json", files={"file": ("a.csv", b"a\n1\n")})
        self.assertEqual(r.status_code, 403)

    def test_cross_origin_is_refused(self):
        r = requests.post(BASE + "/api/open-output-folder", headers={**H, "Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)

    def test_dns_rebinding_host_is_refused(self):
        r = requests.get(BASE + "/api/status", headers={"Host": f"evil.example:{PORT}"})
        self.assertEqual(r.status_code, 403)

    def test_no_wildcard_cors(self):
        r = requests.get(BASE + "/api/status", headers={"Origin": "https://evil.example"})
        self.assertNotIn("access-control-allow-origin", {k.lower() for k in r.headers})

    def test_path_traversal_filename_stays_in_output(self):
        r = post("/convert/csv-to-json", "../../evil.csv", b"a,b\n1,2\n")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(os.path.exists(os.path.join(OUT, "evil.json")))


class ConversionTests(unittest.TestCase):
    def test_status(self):
        data = requests.get(BASE + "/api/status").json()
        self.assertEqual(data["status"], "running")
        self.assertEqual(data["output_dir"], OUT)

    def test_image_formats(self):
        for fmt in ["JPG", "WEBP", "BMP", "TIFF", "GIF", "ICO"]:
            with self.subTest(fmt=fmt):
                r = post("/convert/image", "pic.png", png_bytes(mode="RGBA"), target_format=fmt)
                self.assertEqual(r.status_code, 200, r.text[:200])
                Image.open(io.BytesIO(r.content)).verify()

    def test_svg_input(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80"><circle cx="40" cy="40" r="30" fill="red"/></svg>'
        r = post("/convert/image", "logo.svg", svg, target_format="PNG")
        self.assertEqual(r.status_code, 200, r.text[:200])
        self.assertEqual(Image.open(io.BytesIO(r.content)).size, (120, 80))

    def test_compress_hits_target(self):
        for kb in (2, 20):
            r = post("/compress/image", "noise.png", png_bytes(1200, 900, noisy=True), size_kb=kb)
            self.assertEqual(r.status_code, 200)
            self.assertLessEqual(len(r.content), kb * 1024)

    def test_pdf_compress_never_grows(self):
        pdf = post("/convert/image-to-pdf", "noise.png", png_bytes(1200, 900, noisy=True)).content
        for level in ("low", "medium", "high"):
            r = post("/compress/pdf", "noise.pdf", pdf, level=level)
            self.assertEqual(r.status_code, 200)
            self.assertLessEqual(len(r.content), len(pdf))
        self.assertLess(len(post("/compress/pdf", "noise.pdf", pdf, level="high").content), len(pdf) // 2)

    def test_csv_to_excel_keeps_numbers(self):
        import openpyxl
        r = post("/convert/csv-to-excel", "t.csv", b"id,qty,price,phone\n007,3,1.5,9876543210123456\n")
        rows = list(openpyxl.load_workbook(io.BytesIO(r.content)).active.values)
        self.assertEqual(rows[1], ("007", 3, 1.5, "9876543210123456"))

    def test_output_names_have_no_uuid(self):
        r = post("/convert/toml-to-json", "conf.toml", b'[a]\nb = 1\n')
        self.assertIn('filename="conf.json"', r.headers["content-disposition"])

    def test_markdown_to_pdf(self):
        r = post("/dev/md-to-pdf", "notes.md", b"# Hi\n\n- one\n- two\n")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_data_round_trip(self):
        js = post("/convert/csv-to-json", "p.csv", b"name,age\nAsha,24\n").json()
        self.assertEqual(js, [{"name": "Asha", "age": "24"}])
        csv = post("/convert/json-to-csv", "p.json", json.dumps(js).encode()).text
        self.assertEqual(csv.splitlines(), ["name,age", "Asha,24"])

    def test_archive_repack(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("hello.txt", "hi")
        r = post("/convert/archive", "a.zip", buf.getvalue(), target_format="gztar")
        self.assertEqual(r.status_code, 200)
        self.assertIn("a.tar.gz", r.headers["content-disposition"])


@unittest.skipUnless(HAS_FFMPEG, "FFmpeg not available")
class MediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import subprocess
        cls.clip = os.path.join(_TMP, "clip.mp4")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=2:size=160x120:rate=10",
                        "-f", "lavfi", "-i", "sine=duration=2", "-shortest", "-y", cls.clip], check=True)
        cls.long = os.path.join(_TMP, "long.mp4")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=duration=60:size=1280x720:rate=30",
                        "-c:v", "libx264", "-preset", "ultrafast", "-y", cls.long], check=True)

    def test_extract_audio_and_gif(self):
        data = read(self.clip)
        r = post("/extract/audio", "clip.mp4", data, format="mp3")
        self.assertEqual(r.status_code, 200)
        r = post("/convert/video-to-gif", "clip.mp4", data, fps=5, width=120)
        self.assertTrue(r.content.startswith(b"GIF"))

    def test_same_file_twice_does_not_hang(self):
        data = read(self.clip)
        for _ in range(2):
            self.assertEqual(post("/convert/media", "clip.mp4", data, target_format="mkv").status_code, 200)

    def test_progress_and_cancel(self):
        result = {}
        data = read(self.long)
        t = threading.Thread(target=lambda: result.setdefault("r", post("/convert/media", "long.mp4", data, target_format="webm", job_id="t1")))
        t.start()
        progress = None
        for _ in range(100):
            time.sleep(0.2)
            progress = requests.get(BASE + "/api/progress/t1").json().get("progress")
            if progress:
                break
        self.assertIsNotNone(progress, "no progress reported")
        requests.post(BASE + "/api/cancel/t1", headers=H)
        t.join(timeout=30)
        self.assertEqual(result["r"].status_code, 499)
        self.assertFalse(os.path.exists(os.path.join(OUT, "long.webm")), "half-written output left behind")


class AppTests(unittest.TestCase):
    def test_settings_round_trip_and_key_not_exposed(self):
        other = os.path.join(_TMP, "other_out")
        r = requests.post(BASE + "/api/settings", json={"output_dir": other, "anthropic_api_key": "sk-ant-secret"}, headers=H)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["has_api_key"])
        self.assertNotIn("sk-ant-secret", r.text)
        post("/convert/csv-to-json", "moved.csv", b"a\n1\n")
        self.assertTrue(os.path.exists(os.path.join(other, "moved.json")))
        requests.post(BASE + "/api/settings", json={"output_dir": OUT, "anthropic_api_key": ""}, headers=H)

    def test_bad_output_folder_rejected(self):
        bad = os.path.join(_TMP, "file_not_folder")
        open(bad, "w").close()
        r = requests.post(BASE + "/api/settings", json={"output_dir": bad}, headers=H)
        self.assertEqual(r.status_code, 400)

    def test_translator_needs_key(self):
        r = requests.post(BASE + "/api/dev/translate", json={"source_lang": "python", "target_lang": "java", "code": "print(1)"}, headers=H)
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.json().get("needs_key"))

    def test_temp_cleanup(self):
        old = os.path.join(api_module.TEMP_DIR, "old-upload")
        os.makedirs(old, exist_ok=True)
        past = time.time() - 3 * 3600
        os.utime(old, (past, past))
        fresh = os.path.join(api_module.TEMP_DIR, "fresh-upload")
        os.makedirs(fresh, exist_ok=True)
        api_module.clean_temp()
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.exists(fresh))
        shutil.rmtree(fresh, ignore_errors=True)

    def test_previews(self):
        post("/convert/image", "thumbme.png", png_bytes(800, 600), target_format="PNG")
        r = requests.get(BASE + "/api/preview/thumbme.png?size=200")
        self.assertEqual(r.headers["content-type"], "image/png")
        self.assertEqual(max(Image.open(io.BytesIO(r.content)).size), 200)
        pdf = post("/convert/image-to-pdf", "page.png", png_bytes()).content
        r = requests.post(BASE + "/api/preview", files={"file": ("page.pdf", pdf)}, headers=H)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(requests.get(BASE + "/api/preview/..%5C..%5Cwin.ini").status_code, 404)

    def test_status_has_accent_key(self):
        self.assertIn("accent", requests.get(BASE + "/api/status").json())

    def test_capabilities(self):
        caps = requests.get(BASE + "/api/capabilities").json()
        self.assertEqual(set(caps), {"word", "libreoffice", "ffmpeg"})


if __name__ == "__main__":
    unittest.main()
