"""Inventory effective raster PPI at actual placement size in a PPTX or PDF."""

import argparse
import io
import json
import math
from pathlib import Path
import posixpath
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile


def record(page, name, w, h, xin, yin, limit, fx=1, fy=1):
    if min(w, h, xin, yin, fx, fy) <= 0:
        raise ValueError("invalid size or crop")
    ppi = min(w * fx / xin, h * fy / yin)
    return dict(
        page=page,
        name=name,
        px=[w, h],
        mm=[round(v * 25.4, 2) for v in (xin, yin)],
        ppi=round(ppi, 1),
        below=round(ppi, 1) < limit,
    )


def pdf(path, limit, skipped):
    import pymupdf

    with pymupdf.open(path) as doc:
        if not doc.is_pdf or doc.needs_pass:
            raise ValueError("expected readable PDF")
        for n, page in enumerate(doc, 1):
            for i, pic in enumerate(page.get_image_info(), 1):
                a, b, c, d, _, _ = pic["transform"]
                if min(math.hypot(a, b), math.hypot(c, d)) == 0:
                    skipped.append([n, i, "zero extent"])
                    continue
                yield record(
                    n,
                    f"image {i}",
                    pic["width"],
                    pic["height"],
                    math.hypot(a, b) / 72,
                    math.hypot(c, d) / 72,
                    limit,
                )


def relations(z, part):
    directory, file = posixpath.split(part)
    root = ET.fromstring(z.read(posixpath.join(directory, "_rels", file + ".rels")))
    return {
        e.get("Id"): posixpath.normpath(posixpath.join(directory, e.get("Target"))).lstrip("/")
        for e in root
        if e.get("TargetMode") != "External"
    }


def pptx(path, limit, skipped):
    from PIL import Image

    r = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    with ZipFile(path) as z:
        pres = "ppt/presentation.xml"
        ids = relations(z, pres)
        slides = ET.fromstring(z.read(pres)).findall("./{*}sldIdLst/{*}sldId")
        if not slides:
            raise ValueError("missing slide list")
        for n, slide in enumerate(slides, 1):
            part = ids[slide.get(r + "id")]
            tree = ET.fromstring(z.read(part)).find("./{*}cSld/{*}spTree")
            links = relations(z, part)
            for pic in tree.findall(".//{*}pic"):
                name = pic.find("./{*}nvPicPr/{*}cNvPr").get("name")
                try:
                    if pic not in tree:
                        raise ValueError("nested or grouped")
                    fill = pic.find("./{*}blipFill")
                    if (
                        fill is None
                        or fill.find("./{*}tile") is not None
                        or fill.find(".//{*}svgBlip") is not None
                    ):
                        raise ValueError("unsupported fill or SVG")
                    dest = fill.find("./{*}stretch/{*}fillRect")
                    if dest is not None and any(int(v) for v in dest.attrib.values()):
                        raise ValueError("destination offsets")
                    media = links.get(fill.find("./{*}blip").get(r + "embed"))
                    if not media or Path(media).suffix.lower() not in (
                        ".jpg",
                        ".jpeg",
                        ".png",
                        ".bmp",
                        ".gif",
                        ".tif",
                        ".tiff",
                        ".webp",
                    ):
                        raise ValueError("linked or unsupported media")
                    ext = pic.find("./{*}spPr/{*}xfrm/{*}ext")
                    if ext is None:
                        raise ValueError("unknown placement")
                    crop = fill.find("./{*}srcRect")
                    l, t, rt, b = [
                        int(crop.get(key, 0)) / 100000 if crop is not None else 0 for key in "ltrb"
                    ]
                    with Image.open(io.BytesIO(z.read(media))) as im:
                        yield record(
                            n,
                            name,
                            *im.size,
                            int(ext.get("cx")) / 914400,
                            int(ext.get("cy")) / 914400,
                            limit,
                            1 - l - rt,
                            1 - t - b,
                        )
                except (ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
                    skipped.append([n, name, str(exc)])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--target", type=float, default=300)
    p.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 on low PPI, skipped entries or no measured images",
    )
    a = p.parse_args()
    if not math.isfinite(a.target) or a.target <= 0:
        p.error("target must be positive and finite")
    reader = {".pdf": pdf, ".pptx": pptx}.get(a.file.suffix.lower())
    if not reader:
        p.error("pass a PDF or PPTX")
    skipped = []
    try:
        all_rows = list(reader(a.file, a.target, skipped))
        tiny = [row for row in all_rows if max(row["px"]) <= 2]
        rows = [row for row in all_rows if max(row["px"]) > 2]
    except (
        ImportError,
        ValueError,
        OSError,
        RuntimeError,
        BadZipFile,
        KeyError,
        ET.ParseError,
        AttributeError,
    ) as exc:
        p.error(str(exc))
    low = sum(row["below"] for row in rows)
    print(
        json.dumps(
            dict(
                target=a.target,
                measured=len(rows),
                below=low,
                skipped=skipped,
                tiny_tiles=tiny,
                images=rows,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )
    return int(a.strict and bool(low or skipped or not rows))


if __name__ == "__main__":
    raise SystemExit(main())
