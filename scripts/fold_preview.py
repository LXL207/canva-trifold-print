"""Create a five-page digital roll-fold proof from two PDF trim boxes."""

import argparse
from pathlib import Path
import pymupdf as pdf
from fold_spec import make_geometry, positive, POINTS_PER_MM as MM, PDF_TOLERANCE_MM


def proof(src, cover, allowance):
    if not src.is_pdf or src.needs_pass or len(src) != 2:
        raise ValueError("Need a readable two-page PDF")
    boxes = []
    for page in src:
        if page.rotation:
            raise ValueError("Need upright coordinates")
        crop = page.cropbox
        box = page.trimbox - (crop.x0, crop.y0, crop.x0, crop.y0)
        if not page.rect.contains(box) or box.is_empty:
            raise ValueError("Invalid or clipped TrimBox")
        boxes.append(box)
    w, h = boxes[0].width, boxes[0].height
    if max(abs(w - boxes[1].width), abs(h - boxes[1].height)) > PDF_TOLERANCE_MM * MM:
        raise ValueError("Different trim dimensions")
    g = make_geometry(w / MM, h / MM, "roll", cover, allowance, 0, 0)
    wide = g["closed_mm"][0] * MM
    flap = wide - allowance * MM
    right = cover == "right"
    out = pdf.open()

    def add(label, width):
        page = out.new_page(width=width, height=h)
        toc.append([1, label, len(out)])
        return page

    def place(page, index, start, length, offset=0):
        box = boxes[index]
        clip = pdf.Rect(box.x0 + start, box.y0, box.x0 + start + length, box.y1)
        dest = pdf.Rect(offset, 0, offset + length, h)
        page.show_pdf_page(dest, src, index, clip=clip, keep_proportion=False)

    toc = []
    place(add("封面", wide), 0, w - wide if right else 0, wide)
    place(add("封底", wide), 0, flap if right else wide, wide)
    spread = add("翻开封面", wide * 2)
    # The shorter flap leaves a sliver of the middle inner panel visible.
    place(spread, 1, 0 if right else wide + flap, 2 * wide - flap, 0 if right else flap)
    place(spread, 0, 0 if right else w - flap, flap, 2 * wide - flap if right else 0)
    place(add("内侧展开", w), 1, 0, w)
    place(add("外侧展开", w), 0, 0, w)
    out.set_toc(toc)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cover", choices=["left", "right"], default="right")
    p.add_argument("--allowance", type=positive, default=3)
    a = p.parse_args()
    if a.out.suffix.lower() != ".pdf":
        p.error("proof output must be .pdf")
    try:
        with pdf.open(a.input) as src, proof(src, a.cover, a.allowance) as result:
            data = result.tobytes(garbage=3, deflate=True)
        with a.out.open("xb") as f:
            f.write(data)
    except (ValueError, OSError, RuntimeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
