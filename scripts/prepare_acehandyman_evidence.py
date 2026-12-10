"""Crop/redact supplied screenshots without synthesizing or rewriting evidence.

Requires Pillow. Coordinates match the reviewed source dimensions; unexpected
dimensions are rejected so a different screenshot cannot silently leak data.
"""
import argparse
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw


def prepare(source, output, kind, top=90):
    if source.resolve() == output.resolve():
        raise ValueError("Keep the source screenshot unchanged.")
    original = source.read_bytes()
    with Image.open(source) as image:
        image = image.convert("RGB")
        if kind == "email":
            if not 75 <= top <= 95:
                raise ValueError("Use the reviewed recipient-header crop.")
            image = image.crop((0, top, image.width, image.height))
        else:
            expected, boxes = {
                "requests": ((2786, 396), [(318, 105, 835, 347)]),
                "intake": ((1062, 778), [(100, 125, 1045, 169),
                                         (100, 173, 1045, 215),
                                         (225, 216, 1045, 257)]),
                "input": ((1122, 994), [(306, 209, 1105, 253),
                                        (321, 274, 1105, 318),
                                        (310, 335, 1105, 383)]),
            }[kind]
            if image.size != expected:
                raise ValueError(f"Unexpected source dimensions: {image.size}")
            draw = ImageDraw.Draw(image)
            for box in boxes:
                draw.rectangle(box, fill="#202124")
        # A fresh image removes all source metadata, including textual chunks.
        clean = Image.new("RGB", image.size, "white")
        clean.paste(image)
        output.parent.mkdir(parents=True, exist_ok=True)
        clean.save(output, format="PNG", optimize=True)
    if hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256(original).digest():
        raise RuntimeError("Source changed during processing.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--kind", choices=["email", "requests", "intake", "input"], required=True)
    parser.add_argument("--top", type=int, default=90)
    args = parser.parse_args()
    prepare(args.source, args.output, args.kind, args.top)
