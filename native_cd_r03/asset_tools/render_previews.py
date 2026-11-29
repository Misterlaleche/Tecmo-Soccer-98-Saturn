#!/usr/bin/env python3
"""Render original decoded indexed textures for binary-format inspection.

No generated art, repainting, or guessed layout. Each PNG is one original
pixel plane using its resource's original RGB555 palette.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import struct
from PIL import Image, ImageDraw


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=Path(__file__).resolve().parent.parent / "assets")
    args = parser.parse_args()
    manifest = json.loads((args.assets / "export_manifest.json").read_text())
    output = args.assets / "previews"
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for resource in manifest["resources"]:
        data = (args.assets / resource["name"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != resource["sha256"]:
            raise ValueError("Decoded resource hash changed")
        layout = resource["layout"]
        words = struct.unpack_from(">" + "H" * layout["palette_colors"], data, layout["palette_offset"])
        rgb = []
        for value in words:
            rgb.extend(((value & 31) * 255 // 31,
                        ((value >> 5) & 31) * 255 // 31,
                        ((value >> 10) & 31) * 255 // 31))
        planes = []
        for texture in layout["textures"]:
            if texture["mode"] != 2:
                raise ValueError("Preview currently supports original mode2 indexed8")
            start, count = texture["payload_offset"], texture["bytes"]
            pixels = data[start:start + count]
            if hashlib.sha256(pixels).hexdigest() != texture["sha256"]:
                raise ValueError("Decoded pixel plane hash changed")
            image = Image.frombytes("P", (texture["width"], texture["height"]), pixels)
            image.putpalette(rgb)
            image = image.convert("RGB")
            name = resource["name"].replace(".", "_") + f"_{texture['index']:02d}.png"
            image.save(output / name)
            planes.append(image)
            results.append({"source": resource["name"], "plane": texture["index"], "preview": str(output / name),
                            "width": image.width, "height": image.height, "pixel_sha256": texture["sha256"]})
        if len(planes) > 1:
            width = max(p.width for p in planes)
            height = max(p.height for p in planes)
            contact = Image.new("RGB", (width * 2, (height + 20) * ((len(planes) + 1) // 2)), (28, 28, 28))
            draw = ImageDraw.Draw(contact)
            for i, plane in enumerate(planes):
                x, y = (i % 2) * width, (i // 2) * (height + 20)
                draw.text((x + 4, y + 3), f"{resource['name']} plane {i}", fill=(255, 255, 255))
                contact.paste(plane, (x, y + 20))
            contact.save(output / (resource["name"].replace(".", "_") + "_contact.png"))
            if len(planes) == 4 and len({plane.size for plane in planes}) == 1:
                assembled = Image.new("RGB", (width * 2, height * 2))
                for i, plane in enumerate(planes):
                    assembled.paste(plane, ((i % 2) * width, (i // 2) * height))
                assembled.save(output / (resource["name"].replace(".", "_") + "_assembled.png"))
    (output / "preview_manifest.json").write_text(json.dumps({"schema": "twc98-original-preview-v1", "color_conversion": "BE16 RGB555: R bits0-4, G bits5-9, B bits10-14; bit15 ignored for RGB preview", "preview_scope": "Original standalone texture planes. Four title planes also assembled TL/TR/BL/BR because artwork joins continuously; this visual arrangement alone does not prove original runtime display mode or scaling.", "planes": results}, indent=2) + "\n")
    print(f"Rendered {len(results)} original texture planes")


if __name__ == "__main__":
    main()
