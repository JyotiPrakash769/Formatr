"""Tests for the 2.3 operation engine, format map, presets, history, CLI and watched folders.

Shares the isolated server and folders set up by tests/test_api.py.
"""
import base64
import io
import json
import os
import shutil
import time
import unittest
import zipfile

import requests
from PIL import Image

from tests import test_api as T
from backend import graph, ops, presets, settings
from backend.detect import sniff


def setUpModule():
    try:
        requests.get(T.BASE + "/api/status", timeout=0.5)
    except requests.ConnectionError:
        T.setUpModule()


def op(op_id, files, **params):
    """files: [(name, bytes)]"""
    return requests.post(f"{T.BASE}/api/op/{op_id}", files=[("file", f) for f in files], data=params, headers=T.H, timeout=300)


def out_bytes(res):
    name = res.json()["outputs"][0]["name"]
    return requests.get(f"{T.BASE}/api/output/{name}").content


def webp_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (120, 80), (200, 30, 30)).save(buf, "WEBP")
    return buf.getvalue()


class DetectAndRouteTests(unittest.TestCase):
    def test_magic_bytes_beat_extension(self):
        self.assertEqual(sniff(webp_bytes()[:64], "holiday.jpg"), "webp")
        self.assertEqual(sniff(b"%PDF-1.7\n", "scan"), "pdf")
        self.assertEqual(sniff(b"SQLite format 3\x00", "data.bin"), "sqlite")
        self.assertEqual(sniff(b"Rar!\x1a\x07\x01\x00", "x"), "rar")

    def test_formats_endpoint(self):
        head = base64.b64encode(webp_bytes()[:4096]).decode()
        data = requests.post(T.BASE + "/api/formats", json={"name": "holiday.jpg", "head": head}, headers=T.H).json()
        self.assertEqual(data["format"], "webp")
        targets = {t["format"] for g in data["groups"] for t in g["targets"]}
        self.assertTrue({"png", "jpg", "pdf", "avif"} <= targets)

    def test_routes_are_sensible(self):
        heic = {t["format"] for g in graph.targets_for("heic") for t in g["targets"]}
        self.assertNotIn("mp3", heic)
        self.assertEqual([e.label for e in graph.routes_from("epub")["docx"]], ["E-book to PDF", "PDF to Word"])
        self.assertIn("xlsx", graph.routes_from("sqlite"))


class OperationTests(unittest.TestCase):
    def test_convert_any(self):
        r = op("convert", [("photo.png", T.png_bytes())], target="pdf")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(out_bytes(r).startswith(b"%PDF"))

    def test_two_step_route(self):
        r = op("convert", [("notes.md", b"# Hi\n\ntext\n")], target="docx")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(zipfile.is_zipfile(io.BytesIO(out_bytes(r))))

    def test_never_overwrites(self):
        a = op("csv-json", [("same.csv", b"a\n1\n")]).json()["outputs"][0]["name"]
        b = op("csv-json", [("same.csv", b"a\n2\n")]).json()["outputs"][0]["name"]
        self.assertNotEqual(a, b)
        self.assertEqual(b, "same (2).json")

    def test_pdf_merge_protect_unlock(self):
        pdf = op("convert", [("p.png", T.png_bytes())], target="pdf")
        pdf_bytes = out_bytes(pdf)
        merged = op("pdf-merge", [("a.pdf", pdf_bytes), ("b.png", T.png_bytes()), ("c.pdf", pdf_bytes)], name="joined")
        self.assertEqual(merged.status_code, 200, merged.text)
        import fitz
        self.assertEqual(fitz.open("pdf", out_bytes(merged)).page_count, 3)
        locked = out_bytes(op("pdf-protect", [("joined.pdf", out_bytes(merged))], password="s3cret"))
        self.assertTrue(fitz.open("pdf", locked).needs_pass)
        self.assertEqual(op("pdf-unlock", [("l.pdf", locked)], password="nope").status_code, 400)
        unlocked = out_bytes(op("pdf-unlock", [("l.pdf", locked)], password="s3cret"))
        self.assertFalse(fitz.open("pdf", unlocked).needs_pass)

    def test_bad_page_range_is_a_clear_error(self):
        pdf = out_bytes(op("convert", [("p.png", T.png_bytes())], target="pdf"))
        r = op("pdf-pages", [("p.pdf", pdf)], pages="5")
        self.assertEqual(r.status_code, 400)
        self.assertIn("doesn't exist", r.json()["error"])

    def test_password_zip_round_trip(self):
        r = op("archive-create", [("a.txt", b"hello"), ("b.txt", b"world")], format="zip", password="pw", name="bundle")
        self.assertEqual(r.status_code, 200, r.text)
        z = out_bytes(r)
        self.assertEqual(op("archive-extract", [("bundle.zip", z)]).status_code, 400)  # needs the password
        ex = op("archive-extract", [("bundle.zip", z)], password="pw")
        self.assertEqual(sorted(zipfile.ZipFile(io.BytesIO(out_bytes(ex))).namelist()), ["a.txt", "b.txt"])

    def test_paths_refused_outside_app(self):
        r = requests.post(f"{T.BASE}/api/op/csv-json", data={"paths": json.dumps([__file__])}, headers=T.H)
        self.assertEqual(r.status_code, 400)

    def test_subtitles_and_sqlite(self):
        srt = b"1\n00:00:01,000 --> 00:00:02,500\nHello\n"
        vtt = out_bytes(op("subtitles", [("s.srt", srt)], target="vtt"))
        self.assertTrue(vtt.startswith(b"WEBVTT") and b"00:00:01.000" in vtt)
        import sqlite3
        db = os.path.join(T._TMP, "t.sqlite")
        con = sqlite3.connect(db)
        con.execute("create table people(name text, age int)")
        con.execute("insert into people values ('Asha', 24)")
        con.commit()
        con.close()
        r = op("sqlite-export", [("t.sqlite", T.read(db))], format="xlsx")
        import openpyxl
        ws = openpyxl.load_workbook(io.BytesIO(out_bytes(r))).active
        self.assertEqual(list(ws.values), [("name", "age"), ("Asha", 24)])

    @unittest.skipUnless(T.HAS_FFMPEG, "FFmpeg not available")
    def test_video_compress_to_size(self):
        import subprocess
        clip = os.path.join(T._TMP, "big.mp4")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=duration=8:size=640x360:rate=25",
                        "-f", "lavfi", "-i", "sine=duration=8", "-shortest", "-c:v", "libx264", "-crf", "10", "-y", clip], check=True)
        r = op("video-compress", [("big.mp4", T.read(clip))], target_mb="0.5")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertLessEqual(r.json()["outputs"][0]["size"], 500_000)


class PresetHistoryTests(unittest.TestCase):
    def test_presets(self):
        names = {p["id"] for p in requests.get(T.BASE + "/api/presets").json()}
        self.assertTrue({"whatsapp-video", "email-photo", "to-pdf"} <= names)
        r = requests.post(T.BASE + "/api/presets", json={"name": "Tiny photo", "op": "img-compress", "params": {"size_kb": "50"}}, headers=T.H)
        self.assertEqual(r.status_code, 200, r.text)
        pid = r.json()["id"]
        self.assertTrue(requests.post(f"{T.BASE}/api/presets/{pid}/delete", headers=T.H).json()["deleted"])

    def test_history_records_runs(self):
        op("csv-json", [("hist.csv", b"a\n1\n")])
        items = requests.get(T.BASE + "/api/history").json()
        self.assertEqual(items[0]["op"], "csv-json")
        self.assertTrue(items[0]["ok"])
        self.assertFalse(items[0]["can_rerun"])  # uploads can't be re-run (no original path)


class CliAndWatchTests(unittest.TestCase):
    def test_cli_convert(self):
        from backend import cli
        src = os.path.join(T._TMP, "cli.png")
        Image.new("RGB", (64, 64), "blue").save(src)
        out = os.path.join(T._TMP, "cli_out")
        self.assertEqual(cli.main(["convert", "--to", "jpg", src, "--out", out]), 0)
        self.assertTrue(os.path.exists(os.path.join(out, "cli.jpg")))
        self.assertEqual(cli.main(["preset", "no-such-preset", src]), 2)

    def test_watched_folder(self):
        from backend import watch
        folder = os.path.join(T._TMP, "watched")
        os.makedirs(folder, exist_ok=True)
        entry = watch.add(folder, "to-jpg")
        done = []
        old_poll = watch.POLL_SECONDS
        watch.POLL_SECONDS = 0.3
        watch.start(lambda items: done.extend(items))
        try:
            time.sleep(0.8)  # first pass records what's already there
            Image.new("RGB", (32, 32), "green").save(os.path.join(folder, "new_photo.png"))
            for _ in range(40):
                if done:
                    break
                time.sleep(0.25)
            self.assertTrue(done, "watched folder didn't convert the new file")
            self.assertTrue(done[0][2][0].endswith("new_photo.jpg"))
        finally:
            watch.stop()
            watch.POLL_SECONDS = old_poll
            watch.remove(entry["id"])


if __name__ == "__main__":
    unittest.main()
