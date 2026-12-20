"""Use the local PhotoCraft CLI for reversible edits. Each job needs a new directory."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run(*args):
    result = subprocess.run(
        [CLI, *args], text=True, encoding="utf-8", capture_output=True, timeout=180
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or result.stdout.strip() or "PhotoCraft failed")
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    return result.stdout


def actions(source, steps, target=None):
    argv = ["run", source]
    for command, args in steps:
        argv.extend(["--cmd", command, "--params", json.dumps(args, allow_nan=False)])
    if target:
        argv.extend(["--out", target])
        if target.suffix == ".png":
            argv.extend(["--metadata", "scrub"])
    return [json.loads(line)["result"] for line in run(*argv).splitlines() if line.strip()]


def pixel(src, x, y):
    return actions(src, [("document.pixel", dict(x=x, y=y))])[0]


def info(path):
    return json.loads(run("info", path))


def signature(doc):
    return [doc["width"], doc["height"], len(doc["layers"])]


def bounded(low, high):
    def parse(s):
        n = int(s)
        if not low <= n <= high:
            raise argparse.ArgumentTypeError(f"expected {low}..{high}")
        return n

    return parse


def plan(a, src, width, height):
    if a.mode == "logo":
        x, y = a.seed
        if not (
            0 <= x < width and 0 <= y < height and (x in (0, width - 1) or y in (0, height - 1))
        ):
            raise ValueError("Select a white pixel on the image boundary")
        if min(pixel(src, x, y)) < 0.95:
            raise ValueError("Seed is not opaque white. Check the original and the seed.")
        steps = [
            (
                "select.magicWand",
                dict(x=x, y=y, contiguous=True, antiAlias=True, tolerance=a.tolerance),
            ),
        ]
        if a.tighten:
            steps.extend(
                [
                    ("select.modify.expand", dict(radius=1)),
                    ("select.modify.feather", dict(radius=0.5)),
                ]
            )
        return steps + [("layer.layerMask.hideSelection", {})]
    if a.mode == "grade":
        steps = []
        if a.brightness or a.contrast:
            steps.append(
                (
                    "layer.newAdjustmentLayer.brightnessContrast",
                    dict(brightness=a.brightness, contrast=a.contrast),
                )
            )
        if a.vibrance or a.saturation or a.temperature or a.tint:
            steps.append(
                (
                    "layer.newAdjustmentLayer.vibrance",
                    dict(
                        vibrance=a.vibrance,
                        saturation=a.saturation,
                        temperature=a.temperature,
                        tint=a.tint,
                    ),
                )
            )
        if not steps:
            raise ValueError("Specify at least one nonzero adjustment")
        return steps
    if a.mode == "heal":
        steps = [("layer.duplicate", dict(name="Retouch"))]
        for x, y, size in a.spot:
            if not (0 <= x < width and 0 <= y < height and 1 <= size <= min(5000, width, height)):
                raise ValueError("Spot center or diameter out of range")
            steps.append(
                ("paint.spotHealing", dict(points=[[x, y]], size=size, type="contentAware"))
            )
        return steps
    if a.mode == "stack":
        steps = []
        for layer in a.layer:
            path = layer.resolve(strict=True)
            if path.suffix.lower() != ".png" or signature(info(path)) != [width, height, 1]:
                raise ValueError(f"Supply a single layer on the same canvas: {path.name}")
            steps.extend(
                [
                    (
                        "file.placeEmbedded",
                        dict(
                            path=str(path),
                            scale=100,
                            fit=False,
                            smartObject=False,
                            center=[width / 2, height / 2],
                        ),
                    ),
                    ("layer.renameLayer", dict(name=path.stem)),
                ]
            )
        return steps
    raise ValueError("Unsupported edit")


def process(a, src, folder):
    doc = info(src)
    w, h, count = signature(doc)
    if (
        count != 1
        or doc["depth"] != 8
        or doc["channels"]["composite"] != "RGB"
        or src.suffix.lower() not in (".png", ".jpg", ".jpeg")
    ):
        raise ValueError("Use an 8-bit single-layer RGB(A) PNG or JPEG")
    steps = plan(a, src, w, h)
    psd = folder / "source.psd"
    png = folder / "preview.png"
    actions(src, steps, psd)
    reopened = info(psd)
    layers = reopened["layers"]
    extra = {"grade": len(steps), "stack": len(steps) // 2, "logo": 0, "heal": 1}[a.mode]
    if signature(reopened) != [w, h, 1 + extra]:
        raise ValueError("Unexpected size or layer count after reopening PSD")
    if a.mode == "logo" and not layers[0]["hasMask"]:
        raise ValueError("Layer mask did not survive")
    if a.mode == "grade" and sum(l["kind"] == "Adjustment" for l in layers) != extra:
        raise ValueError("Adjustment layers did not survive")
    actions(psd, [], png)
    if signature(info(png))[:2] != [w, h]:
        raise ValueError("Unexpected preview dimensions")
    if a.mode == "logo":
        if pixel(png, *a.seed)[3] > 0.01:
            raise ValueError("Background was not removed")
        for x, y in a.protect:
            if (
                not (0 <= x < w and 0 <= y < h)
                or max(abs(p - q) for p, q in zip(pixel(png, x, y), pixel(src, x, y))) > 1.1 / 255
            ):
                raise ValueError(f"Protected pixel failed at {x},{y}")
    return dict(
        file=src.name,
        pixels=[w, h],
        layers=[l["name"] for l in layers],
        steps=[
            {
                "command": k,
                **{key: (Path(v).name if key == "path" else v) for key, v in opts.items()},
            }
            for k, opts in steps
        ],
    )


def main():
    global CLI
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="Path to photocraft-cli, otherwise PHOTOCRAFT_CLI or PATH")
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("doctor")
    sub.add_parser("info").add_argument("source", type=Path)
    for mode in ("logo", "grade", "heal", "stack"):
        p = sub.add_parser(mode)
        p.add_argument("inputs", nargs="+" if mode == "grade" else 1, type=Path)
        p.add_argument("--out", required=True, type=Path)
        if mode == "logo":
            p.add_argument("--seed", type=int, nargs=2, default=(0, 0), metavar=("X", "Y"))
            p.add_argument(
                "--protect", type=int, nargs=2, action="append", default=[], metavar=("X", "Y")
            )
            p.add_argument(
                "--tighten",
                action="store_true",
                help="expand background selection 1 px and feather 0.5 px",
            )
            p.add_argument("--tolerance", type=bounded(0, 64), default=8)
        elif mode == "grade":
            for param, low, high in (
                ("brightness", -150, 150),
                ("contrast", -50, 100),
                ("vibrance", -100, 100),
                ("saturation", -100, 100),
                ("temperature", -100, 100),
                ("tint", -100, 100),
            ):
                p.add_argument("--" + param, type=bounded(low, high), default=0)
        elif mode == "heal":
            p.add_argument(
                "--spot",
                type=int,
                nargs=3,
                action="append",
                required=True,
                metavar=("X", "Y", "DIAMETER"),
            )
        else:
            p.add_argument("--layer", type=Path, action="append", required=True)
    a = parser.parse_args()
    exe = a.cli or os.getenv("PHOTOCRAFT_CLI")
    cfg = Path.home() / ".config" / "canva-trifold-print" / "photocraft-cli.txt"
    if not exe and cfg.is_file():
        exe = cfg.read_text(encoding="utf-8-sig").strip()
        if not Path(exe).is_absolute():
            parser.error("Expected absolute PhotoCraft CLI path in user config")
    CLI = shutil.which(exe or "photocraft-cli")
    if not CLI:
        parser.error(
            "PhotoCraft CLI unavailable. Set PHOTOCRAFT_CLI or --cli to a trusted executable."
        )
    try:
        version = run("--version").strip()
        if a.mode == "doctor":
            cmds = {line.split()[0] for line in run("commands").splitlines() if line.strip()}
            needed = {
                "select.magicWand",
                "select.modify.expand",
                "select.modify.feather",
                "layer.layerMask.hideSelection",
                "layer.newAdjustmentLayer.vibrance",
                "layer.newAdjustmentLayer.brightnessContrast",
                "paint.spotHealing",
                "layer.duplicate",
                "file.placeEmbedded",
                "layer.renameLayer",
                "document.pixel",
            }
            result = dict(version=version, missing=sorted(needed - cmds))
        elif a.mode == "info":
            result = info(a.source.resolve(strict=True))
        else:
            if a.out.exists() or a.out.is_symlink():
                raise ValueError("Output exists. Choose a new directory.")
            inputs = [f.resolve(strict=True) for f in a.inputs]
            result = dict(version=version, mode=a.mode, files=[])
            if a.mode == "logo":
                result["protected_pixels"] = a.protect
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for i, source in enumerate(inputs, 1):
                    folder = root if len(inputs) == 1 else root / f"{i:03d}"
                    folder.mkdir(exist_ok=True)
                    result["files"].append(
                        dict(
                            directory=folder.relative_to(root).as_posix(),
                            **process(a, source, folder),
                        )
                    )
                (root / "recipe.json").write_text(
                    json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                shutil.copytree(root, a.out)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(bool(result.get("missing")))
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
