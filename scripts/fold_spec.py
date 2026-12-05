"""Calculate two-sided tri-fold geometry and optionally inspect a print PDF."""

import argparse
import json
import math
from pathlib import Path


POINTS_PER_MM = 72 / 25.4
PDF_TOLERANCE_MM = 0.15


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("expected a positive finite number")
    return number


def nonnegative(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("expected a nonnegative finite number")
    return number


def make_geometry(width, height, fold, cover, allowance, inset, bleed):
    if fold == "z" and allowance:
        raise ValueError("Z-fold uses equal panels. Omit --allowance or set it to 0.")
    if fold == "roll" and allowance == 0:
        raise ValueError("Roll fold requires a positive fold-in allowance.")

    wide = (width + allowance) / 3
    widths = [wide - allowance, wide, wide]
    roles = ["fold-in flap", "back cover", "front cover"]
    if fold == "roll" and cover == "left":
        widths.reverse()
        roles.reverse()
    if min(widths) <= 2 * inset:
        raise ValueError("The fold allowance or inset leaves no safe area in the smallest panel.")

    outer_folds = [widths[0], widths[0] + widths[1]]
    inner_folds = [width - position for position in reversed(outer_folds)]

    def side(folds):
        boundaries = [0, *folds, width]
        return {
            "panel_widths_mm": [hi - lo for lo, hi in zip(boundaries, boundaries[1:])],
            "folds_from_left_trim_mm": folds,
            "safe_x_intervals_mm": [
                [lo + inset, hi - inset] for lo, hi in zip(boundaries, boundaries[1:])
            ],
        }

    result = {
        "fold": fold,
        "trim_mm": [width, height],
        "fold_in_allowance_mm": allowance,
        "inset_mm": inset,
        "bleed_mm_per_edge": bleed,
        "bleed_box_mm": [width + 2 * bleed, height + 2 * bleed],
        "outside": side(outer_folds),
        "inside": side(inner_folds),
    }
    if fold == "roll":
        result["closed_mm"] = [wide, height]
        result["outside"]["roles_left_to_right"] = roles
    return result


def has_fold_marks(page, folds):
    """Find vector marks outside the bleed, above and below each fold."""
    tolerance = PDF_TOLERANCE_MM * POINTS_PER_MM
    bleed = page.bleedbox
    crop = page.cropbox
    bleed_top = bleed.y0 - crop.y0
    bleed_bottom = bleed.y1 - crop.y0
    trim_left = page.trimbox.x0 - crop.x0
    segments = [
        (first, last)
        for drawing in page.get_drawings()
        if drawing.get("color") is not None and drawing.get("stroke_opacity", 0) > 0
        for kind, *coords in drawing["items"]
        if kind == "l" and len(coords) == 2
        for first, last in [coords]
        if abs(first.x - last.x) <= tolerance and abs(first.y - last.y) > tolerance
    ]
    missing = []
    for fold in folds:
        expected_x = trim_left + fold * POINTS_PER_MM
        y_bounds = [
            sorted((first.y, last.y))
            for first, last in segments
            if abs(first.x - expected_x) <= tolerance and abs(last.x - expected_x) <= tolerance
        ]
        if not any(high < bleed_top + tolerance for _, high in y_bounds):
            missing.append(f"{fold:.3f} mm top")
        if not any(low > bleed_bottom - tolerance for low, _ in y_bounds):
            missing.append(f"{fold:.3f} mm bottom")
    return missing


def check_pdf(path, geometry, check_marks):
    try:
        import pymupdf
    except ImportError as exc:
        raise ValueError("PDF inspection requires PyMuPDF. Geometry mode has no dependencies.") from exc

    tolerance = PDF_TOLERANCE_MM * POINTS_PER_MM
    width, height = geometry["trim_mm"]
    bleed_offset = geometry["bleed_mm_per_edge"] * POINTS_PER_MM
    problems = []
    with pymupdf.open(path) as document:
        if not document.is_pdf or len(document) != 2:
            raise ValueError("Expected a two-page PDF with outside first and inside second.")
        for side, page in zip(("outside", "inside"), document):
            trim, bleed, crop = page.trimbox, page.bleedbox, page.cropbox
            if page.rotation != 0:
                problems.append(f"{side}: page rotation is {page.rotation}°. Use upright landscape page coordinates.")
                continue
            if abs(trim.width - width * POINTS_PER_MM) > tolerance:
                problems.append(f"{side}: trim width {trim.width / POINTS_PER_MM:.3f} mm")
            if abs(trim.height - height * POINTS_PER_MM) > tolerance:
                problems.append(f"{side}: trim height {trim.height / POINTS_PER_MM:.3f} mm")
            margin = (trim.x0 - bleed.x0, trim.y0 - bleed.y0, bleed.x1 - trim.x1, bleed.y1 - trim.y1)
            if any(abs(value - bleed_offset) > tolerance for value in margin):
                values = ", ".join(f"{value / POINTS_PER_MM:.3f}" for value in margin)
                problems.append(f"{side}: bleed left/top/right/bottom {values} mm")
            overflow = (crop.x0 - bleed.x0, crop.y0 - bleed.y0, bleed.x1 - crop.x1, bleed.y1 - crop.y1)
            if any(value > tolerance for value in overflow):
                problems.append(f"{side}: the visible CropBox clips the BleedBox")
            if check_marks:
                folds = geometry[side]["folds_from_left_trim_mm"]
                missing = has_fold_marks(page, folds)
                if missing:
                    problems.append(f"{side}: missing fold marks at {', '.join(missing)}")
    return problems


def round_measurements(value):
    if isinstance(value, dict):
        return {key: round_measurements(item) for key, item in value.items()}
    if isinstance(value, list):
        return [round_measurements(item) for item in value]
    if isinstance(value, float):
        return round(value, 3)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=positive, default=297, help="trim width in mm")
    parser.add_argument("--height", type=positive, default=210, help="trim height in mm")
    parser.add_argument("--fold", choices=("roll", "z"), default="roll")
    parser.add_argument("--cover", choices=("left", "right"), default="right", help="outside cover in roll-fold mode")
    parser.add_argument("--allowance", type=nonnegative, help="fold-in reduction in mm. Defaults to 3 for roll and 0 for Z.")
    parser.add_argument("--inset", type=nonnegative, default=5, help="safe inset from trim and fold in mm")
    parser.add_argument("--bleed", type=nonnegative, default=3, help="expected bleed in mm per edge")
    parser.add_argument("--pdf", type=Path, help="optional two-page PDF, outside then inside")
    parser.add_argument("--check-fold-marks", action="store_true", help="also require vertical vector marks beyond the bleed")
    args = parser.parse_args()

    if args.check_fold_marks and not args.pdf:
        parser.error("--check-fold-marks requires --pdf")
    allowance = args.allowance
    if allowance is None:
        allowance = 3 if args.fold == "roll" else 0

    try:
        geometry = make_geometry(args.width, args.height, args.fold, args.cover, allowance, args.inset, args.bleed)
        if args.pdf:
            issues = check_pdf(args.pdf, geometry, args.check_fold_marks)
            geometry["pdf_check"] = {"passed": not issues, "issues": issues}
    except (ValueError, OSError, RuntimeError) as error:
        parser.error(str(error))

    print(json.dumps(round_measurements(geometry), indent=2, ensure_ascii=False))
    return int(bool(geometry.get("pdf_check", {}).get("issues")))


if __name__ == "__main__":
    raise SystemExit(main())
