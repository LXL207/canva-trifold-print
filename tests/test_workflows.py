"""Run with python -m unittest discover -s tests -v. Optional integrations skip if absent."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
cfg = Path.home() / ".config" / "canva-trifold-print" / "photocraft-cli.txt"
CLI = shutil.which(
    os.environ.get("PHOTOCRAFT_CLI")
    or (cfg.read_text(encoding="utf-8-sig").strip() if cfg.is_file() else "photocraft-cli")
)


def fixture():
    # 80 x 80 lossless RGB test pattern with white margin, enclosed white center and one speck.
    def chunk(key, data):
        return struct.pack(">I", len(data)) + key + data + struct.pack(">I", zlib.crc32(key + data))

    def rgb(x, y):
        if (x, y) == (20, 20):
            return b"\0\0\0"
        if 10 <= max(abs(x - 40), abs(y - 40)) < 30:
            return b"\xb0\x59\x40"
        return b"\xff" * 3

    rows = b"".join(b"\0" + b"".join(rgb(x, y) for x in range(80)) for y in range(80))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 80, 80, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


class Workflows(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "色块 test.png"
        self.src.write_bytes(fixture())

    def invoke(self, script, *args, expected=0):
        r = subprocess.run(
            [sys.executable, "-X", "utf8", SCRIPTS / (script + ".py"), *args],
            cwd=self.root,
            text=True,
            encoding="utf8",
            capture_output=True,
            timeout=120,
        )
        self.assertEqual(r.returncode, expected, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def test_fold_geometry(self):
        self.assertEqual(self.invoke("fold_spec")["outside"]["folds_from_left_trim_mm"], [97, 197])
        self.assertEqual(
            self.invoke("fold_spec", "--cover", "left")["inside"]["panel_widths_mm"], [97, 100, 100]
        )
        self.assertEqual(
            self.invoke("fold_spec", "--fold", "z")["inside"]["panel_widths_mm"], [99] * 3
        )
        self.invoke("fold_spec", "--fold", "z", "--allowance", "1", expected=2)

    @unittest.skipUnless(importlib.util.find_spec("pymupdf"), "PyMuPDF optional")
    def test_pdf(self):
        import pymupdf as pdf

        path = self.root / "test.pdf"
        mm = 72 / 25.4
        with pdf.open() as d:
            for colors in (((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 1, 1), (1, 0, 1), (1, 1, 0))):
                page = d.new_page(width=297 * mm, height=210 * mm)
                for i, c in enumerate(colors):
                    page.draw_rect(
                        pdf.Rect(i * 99 * mm, 0, (i + 1) * 99 * mm, 210 * mm), fill=c, color=None
                    )
                page.insert_image(pdf.Rect(0, 0, 72, 72), stream=fixture())
            d.save(path)
        self.invoke("fold_spec", "--pdf", path, "--bleed", "0")
        self.invoke("fold_spec", "--pdf", path, expected=1)
        report = self.invoke("asset_preflight", path, "--strict", expected=1)
        self.assertEqual([row["ppi"] for row in report["images"]], [80, 80])
        for cover, front, pair in (
            ("right", (0, 0, 255), [(0, 255, 255), (255, 0, 0)]),
            ("left", (255, 0, 0), [(0, 0, 255), (255, 255, 0)]),
        ):
            dest = self.root / (cover + ".pdf")
            self.invoke("fold_preview", path, "--cover", cover, "--out", dest)
            with pdf.open(dest) as d:
                self.assertEqual(len(d), 5)
                self.assertEqual(d[0].get_pixmap().pixel(140, 200), front)
                self.assertEqual([d[2].get_pixmap().pixel(x, 200) for x in (140, 420)], pair)
            self.invoke("fold_preview", path, "--out", dest, expected=2)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow optional")
    def test_pptx_crop(self):
        path = self.root / "test.pptx"
        rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        with ZipFile(path, "w") as z:
            z.writestr(
                "ppt/presentation.xml", f'<p {rel}><sldIdLst><sldId r:id="s"/></sldIdLst></p>'
            )
            z.writestr(
                "ppt/_rels/presentation.xml.rels", '<r><ref Id="s" Target="slides/slide2.xml"/></r>'
            )
            z.writestr(
                "ppt/slides/_rels/slide2.xml.rels", '<r><ref Id="i" Target="../media/x.png"/></r>'
            )
            z.writestr("ppt/media/x.png", fixture())
            z.writestr(
                "ppt/slides/slide2.xml",
                f"""<s {rel}><cSld><spTree><pic>
            <nvPicPr><cNvPr name="crop"/></nvPicPr><blipFill><blip r:embed="i"/><srcRect l="25000" r="25000"/></blipFill>
            <spPr><xfrm><ext cx="914400" cy="914400"/></xfrm></spPr></pic></spTree></cSld></s>""",
            )
        self.assertEqual(self.invoke("asset_preflight", path)["images"][0]["ppi"], 40)

    def read_pixel(self, folder, x, y):
        args = [
            CLI,
            "run",
            self.root / folder / "preview.png",
            "--cmd",
            "document.pixel",
            "--params",
            json.dumps(dict(x=x, y=y)),
        ]
        return json.loads(subprocess.check_output(args))["result"]

    @unittest.skipUnless(CLI, "PhotoCraft optional")
    def test_logo(self):
        pc = "photocraft_bridge"
        self.invoke(pc, "doctor")
        self.invoke(pc, "logo", self.src, "--protect", "40", "40", "--tighten", "--out", "mark")
        self.assertEqual(self.read_pixel("mark", 0, 0)[3], 0)
        self.assertEqual(self.read_pixel("mark", 40, 40), [1] * 4)
        self.invoke(pc, "logo", self.src, "--out", "mark", expected=2)
        self.invoke(pc, "logo", self.src, "--protect", "1", "1", "--out", "bad", expected=2)
        self.assertFalse((self.root / "bad").exists())
        self.assertEqual(self.src.read_bytes(), fixture())

    @unittest.skipUnless(CLI, "PhotoCraft optional")
    def test_color_heal_and_layers(self):
        pc = "photocraft_bridge"
        res = self.invoke(
            pc,
            "grade",
            self.src,
            self.src,
            "--contrast",
            "10",
            "--vibrance",
            "22",
            "--out",
            "grade",
        )
        self.assertEqual(len(res["files"][0]["layers"]), 3)
        self.assertNotAlmostEqual(self.read_pixel("grade/002", 25, 25)[0], 176 / 255, places=2)
        self.invoke(pc, "heal", self.src, "--spot", "20", "20", "5", "--out", "heal")
        self.assertGreater(self.read_pixel("heal", 20, 20)[0], 0.4)
        self.assertEqual(self.read_pixel("heal", 40, 40), [1] * 4)
        res = self.invoke(pc, "stack", self.src, "--layer", "heal/preview.png", "--out", "stack")
        self.assertEqual(len(res["files"][0]["layers"]), 2)
        self.assertGreater(self.read_pixel("stack", 20, 20)[0], 0.4)
        self.assertEqual(self.src.read_bytes(), fixture())
