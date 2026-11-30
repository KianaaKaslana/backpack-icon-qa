"""Create a reproducible, synthetic 30-image teaching/evaluation set."""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "synthetic30"
IMAGE_DIR = OUT / "images"
SOURCE = "synthetic-local:Pillow primitive drawing; scripts/create_samples.py; dataset v1"


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def sword(index: int, text: bool = False) -> Image.Image:
    image, draw = canvas()
    palettes = [
        ((198, 217, 228, 255), (92, 132, 156, 255), (221, 176, 90, 255)),
        ((222, 224, 236, 255), (111, 115, 151, 255), (194, 92, 73, 255)),
        ((188, 226, 207, 255), (77, 133, 111, 255), (220, 177, 80, 255)),
        ((229, 205, 173, 255), (139, 99, 66, 255), (91, 121, 174, 255)),
    ]
    blade, edge, accent = palettes[index % len(palettes)]
    # Soft cast shadow and a straight, readable sword silhouette.
    draw.ellipse((79, 212, 177, 239), fill=(35, 44, 62, 54))
    draw.polygon([(112, 135), (128, 31), (144, 135), (128, 158)], fill=blade)
    draw.line([(128, 43), (128, 144)], fill=(255, 255, 255, 190), width=3)
    draw.line([(139, 136), (128, 158), (117, 136)], fill=edge, width=3)
    # Guard, grip, and pommel make the weapon read as a sword rather than a dagger.
    draw.rounded_rectangle((81, 143, 175, 158), radius=6, fill=accent, outline=(58, 52, 56, 255), width=3)
    draw.rounded_rectangle((118, 154, 138, 205), radius=6, fill=edge, outline=(48, 47, 58, 255), width=3)
    for y in (164, 175, 186, 197):
        draw.line((120, y, 136, y - 4), fill=(239, 221, 174, 230), width=2)
    draw.ellipse((116, 201, 140, 225), fill=accent, outline=(48, 47, 58, 255), width=3)
    if text:
        draw.rounded_rectangle((55, 15, 201, 44), radius=6, fill=(36, 38, 52, 230))
        draw.text((76, 21), "SWORD", fill=(255, 238, 165, 255))
    return image


def axe(index: int) -> Image.Image:
    image, draw = canvas()
    wood = (128 + index % 3 * 12, 78, 49, 255)
    metal = (172, 190, 202, 255)
    draw.ellipse((77, 213, 177, 238), fill=(35, 44, 62, 50))
    draw.line((128, 213, 128, 73), fill=wood, width=19)
    draw.line((125, 204, 131, 83), fill=(219, 174, 112, 255), width=3)
    draw.polygon([(119, 92), (87, 69), (55, 42), (53, 89), (71, 115), (113, 129)],
                 fill=metal, outline=(47, 56, 68, 255))
    draw.line((57, 47, 67, 99, 111, 122), fill=(245, 249, 255, 230), width=4)
    draw.rounded_rectangle((108, 111, 148, 132), radius=7, fill=(80, 88, 100, 255))
    return image


def shield(index: int) -> Image.Image:
    image, draw = canvas()
    metal = (116 + index * 9, 151, 186, 255)
    draw.ellipse((76, 210, 180, 239), fill=(35, 44, 62, 48))
    draw.polygon([(64, 53), (192, 53), (185, 144), (128, 211), (71, 144)],
                 fill=metal, outline=(54, 60, 76, 255))
    draw.polygon([(83, 71), (173, 71), (166, 138), (128, 180), (90, 138)],
                 fill=(208, 218, 224, 255), outline=(86, 101, 115, 255), width=3)
    draw.line((128, 72, 128, 176), fill=(185, 134, 69, 255), width=8)
    draw.line((90, 120, 166, 120), fill=(185, 134, 69, 255), width=8)
    return image


def bow(index: int) -> Image.Image:
    image, draw = canvas()
    wood = (117, 72 + index * 7, 42, 255)
    draw.ellipse((72, 207, 183, 238), fill=(35, 44, 62, 46))
    draw.arc((43, 35, 196, 218), start=245, end=115, fill=wood, width=17)
    draw.line((119, 48, 133, 215), fill=(224, 214, 183, 255), width=3)
    draw.line((127, 127, 213, 127), fill=(177, 191, 200, 255), width=6)
    draw.polygon([(213, 127), (198, 119), (198, 135)], fill=(177, 191, 200, 255))
    return image


def save(image: Image.Image, name: str) -> str:
    path = IMAGE_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG")
    return path.relative_to(OUT).as_posix()


def main() -> int:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, str]] = []

    def add(name: str, label: str, note: str, image: Image.Image | None = None,
            corrupt: bool = False) -> None:
        if corrupt:
            relative = f"images/{name}"
            (OUT / relative).write_bytes(b"This is deliberately not a decodable image; synthetic negative sample.\n")
        else:
            assert image is not None
            relative = save(image, name)
        records.append({"id": Path(name).stem, "image": relative, "gold_label": label,
                        "source": SOURCE, "annotation_method": "author_assigned_from_synthetic_construction",
                        "notes": note})

    for i in range(1, 11):
        add(f"sword_ok_{i:02}.png", "accept", "人工标签 accept：清晰的剑图标，无文字；符合目标内容。", sword(i))
    for i in range(1, 7):
        add(f"wrong_axe_{i:02}.png", "reject", "人工标签 reject：图像是斧头，不是要求的剑。", axe(i))
    for i in range(1, 5):
        add(f"sword_with_text_{i:02}.png", "reject", "人工标签 reject：是剑，但图中有可读的 SWORD 字样。", sword(i + 1, text=True))
    for i in range(1, 4):
        unclear = sword(i + 1).filter(ImageFilter.GaussianBlur(radius=13))
        add(f"ambiguous_blurred_{i:02}.png", "review", "人工标签 review：重度模糊，目标类别证据不足，应交人工判断。", unclear)
    for i in range(1, 4):
        icon = shield(i) if i != 2 else bow(i)
        category = "盾牌" if i != 2 else "弓"
        add(f"wrong_object_{i:02}.png", "reject", f"人工标签 reject：图像是{category}，不是要求的剑。", icon)
    wrong_size = sword(1).resize((192, 256), Image.Resampling.LANCZOS)
    add("wrong_size_01.png", "reject", "人工标签 reject：内容是剑，但尺寸为 192×256。", wrong_size)
    wrong_size = sword(2).resize((300, 300), Image.Resampling.LANCZOS)
    add("wrong_size_02.png", "reject", "人工标签 reject：内容是剑，但尺寸为 300×300。", wrong_size)
    opaque = Image.new("RGBA", (256, 256), (42, 48, 62, 255))
    opaque.alpha_composite(sword(3))
    add("opaque_background_01.png", "reject", "人工标签 reject：内容是剑，但背景没有透明像素。", opaque)
    add("corrupt_01.png", "reject", "人工标签 reject：文件内容损坏，不能作为有效图标解码。", corrupt=True)

    manifest = OUT / "manifest.csv"
    with manifest.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["id", "image", "gold_label", "source",
                                                   "annotation_method", "notes"])
        writer.writeheader()
        writer.writerows(records)
    print(f"Generated {len(records)} images and labels: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
