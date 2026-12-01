"""Create a 50-image, eight-category synthetic evaluation fixture."""

from __future__ import annotations

import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from create_samples import axe, bow, shield, sword

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "eval_v1"
IMAGE_DIR = OUT / "images"
SOURCE = "self-generated with Pillow primitives; scripts/create_eval_v1.py"
LICENSE = "Original synthetic assets; no third-party images used"
ANNOTATION = "author_assigned_from_synthetic_construction"


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image)


def helmet(index: int, text: bool = False) -> Image.Image:
    image, draw = canvas()
    metal = ((159 + index * 8) % 220, 178, 196, 255)
    draw.ellipse((68, 211, 190, 238), fill=(35, 44, 62, 48))
    draw.pieslice((53, 43, 203, 198), 180, 360, fill=metal, outline=(48, 57, 73, 255), width=5)
    draw.rectangle((55, 117, 201, 151), fill=metal, outline=(48, 57, 73, 255), width=4)
    draw.polygon([(75, 132), (183, 132), (170, 189), (128, 211), (86, 189)],
                 fill=(127, 148, 169, 255), outline=(48, 57, 73, 255))
    draw.rectangle((112, 132, 145, 171), fill=(38, 46, 60, 255))
    draw.line((73, 111, 184, 111), fill=(234, 222, 188, 255), width=7)
    if text:
        draw.text((91, 72), "HELM", fill=(255, 235, 166, 255))
    return image


def potion(index: int, text: bool = False) -> Image.Image:
    image, draw = canvas()
    liquids = [(200, 69, 83, 255), (68, 161, 201, 255), (169, 90, 200, 255), (89, 181, 112, 255)]
    liquid = liquids[index % len(liquids)]
    draw.ellipse((70, 211, 186, 238), fill=(35, 44, 62, 48))
    draw.rectangle((108, 39, 148, 85), fill=(160, 119, 79, 255), outline=(58, 50, 49, 255), width=4)
    draw.rounded_rectangle((92, 72, 164, 96), radius=7, fill=(220, 193, 143, 255), outline=(73, 61, 55, 255), width=3)
    draw.rounded_rectangle((72, 91, 184, 213), radius=38, fill=(203, 225, 238, 120), outline=(83, 105, 127, 255), width=5)
    draw.rounded_rectangle((81, 142, 175, 202), radius=27, fill=liquid)
    draw.ellipse((101, 112, 121, 132), fill=(255, 255, 255, 210))
    draw.ellipse((139, 126, 151, 138), fill=(255, 255, 255, 200))
    if text:
        draw.text((108, 164), "HP", fill=(255, 255, 255, 255))
    return image


def herb(index: int) -> Image.Image:
    image, draw = canvas()
    greens = [(63, 143, 83, 255), (78, 161, 101, 255), (77, 132, 76, 255), (106, 158, 67, 255)]
    green = greens[index % len(greens)]
    draw.ellipse((71, 211, 184, 237), fill=(35, 44, 62, 45))
    draw.line((128, 211, 128, 68), fill=(78, 112, 58, 255), width=9)
    for box, angle in [((59, 91, 131, 149), 0), ((124, 67, 199, 126), 0),
                       ((43, 145, 121, 197), 0), ((136, 132, 210, 189), 0)]:
        draw.ellipse(box, fill=green, outline=(48, 91, 57, 255), width=4)
        mid_y = (box[1] + box[3]) // 2
        draw.line((box[0] + 9, mid_y, box[2] - 7, mid_y), fill=(202, 217, 144, 255), width=3)
    draw.ellipse((112, 45, 144, 77), fill=(229, 183, 74, 255), outline=(95, 74, 45, 255), width=3)
    return image


def gem(index: int) -> Image.Image:
    image, draw = canvas()
    gems = [(87, 179, 218, 255), (190, 98, 173, 255), (104, 196, 150, 255), (211, 116, 77, 255)]
    color = gems[index % len(gems)]
    draw.ellipse((69, 208, 188, 239), fill=(35, 44, 62, 47))
    draw.polygon([(128, 38), (190, 91), (169, 175), (128, 215), (87, 175), (65, 91)],
                 fill=color, outline=(52, 64, 83, 255))
    draw.polygon([(128, 38), (128, 215), (87, 175), (98, 92)], fill=(255, 255, 255, 75))
    draw.polygon([(128, 38), (158, 92), (169, 175), (128, 215)], fill=(31, 48, 82, 48))
    draw.line((76, 92, 180, 92), fill=(240, 246, 255, 210), width=5)
    return image


CATEGORIES = [
    ("sword", "剑", sword),
    ("axe", "斧", axe),
    ("bow", "弓", bow),
    ("shield", "盾", shield),
    ("helmet", "头盔", helmet),
    ("potion", "药水", potion),
    ("herb", "草药", herb),
    ("gem", "宝石", gem),
]
DRAW_BY_KEY = {key: draw for key, _, draw in CATEGORIES}
LABEL_BY_KEY = {key: label for key, label, _ in CATEGORIES}


def save_png(image: Image.Image, filename: str) -> str:
    path = IMAGE_DIR / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG")
    return path.relative_to(OUT).as_posix()


def main() -> int:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, str]] = []

    def add(
        sample_id: str,
        expected_key: str,
        label: str,
        note: str,
        image: Image.Image | None = None,
        filename: str | None = None,
        image_format: str = "PNG",
        corrupt: bool = False,
    ) -> None:
        expected_category = LABEL_BY_KEY[expected_key]
        filename = filename or f"{sample_id}.png"
        relative = f"images/{filename}"
        path = IMAGE_DIR / filename
        if corrupt:
            path.write_bytes(b"Deliberately corrupted synthetic image; not a valid PNG.\n")
        else:
            assert image is not None
            if image_format == "JPEG":
                background = Image.new("RGB", image.size, (246, 244, 238))
                background.paste(image, mask=image.getchannel("A"))
                background.save(path, format="JPEG", quality=92)
            else:
                image.save(path, format=image_format)
        records.append({
            "id": sample_id,
            "image": relative,
            "expected_category": expected_category,
            "gold_label": label,
            "source": SOURCE,
            "license": LICENSE,
            "annotation_method": ANNOTATION,
            "notes": note,
        })

    # Four clear positive examples for each expected item category.
    for key, category, draw in CATEGORIES:
        for variant in range(1, 5):
            add(
                f"{key}_accept_{variant:02}", key, "accept",
                f"构造标签 accept：清晰的{category}图标，无文字，格式与尺寸规则符合。",
                draw(variant),
            )

    # One clear hard-negative category mismatch for each expected category.
    for index, (expected_key, expected_category, _) in enumerate(CATEGORIES):
        actual_key, actual_category, actual_draw = CATEGORIES[(index + 1) % len(CATEGORIES)]
        add(
            f"{expected_key}_wrong_category", expected_key, "reject",
            f"构造标签 reject：目标类别是{expected_category}，图中实际为{actual_category}。",
            actual_draw(index + 1),
        )

    # Text-bearing icons are content failures despite otherwise valid PNG structure.
    for key, category in [("sword", "剑"), ("potion", "药水"), ("helmet", "头盔")]:
        icon = DRAW_BY_KEY[key](2, text=True)
        add(f"{key}_with_text", key, "reject",
            f"构造标签 reject：图中是{category}，但额外带有可读文字。", icon)

    # Hard rule failures: wrong dimensions, wrong format, opaque background, corrupt bytes.
    add("bow_wrong_size", "bow", "reject", "构造标签 reject：图标尺寸为 192×256，不符合 256×256。",
        DRAW_BY_KEY["bow"](1).resize((192, 256), Image.Resampling.LANCZOS))
    add("gem_wrong_format", "gem", "reject", "构造标签 reject：文件实际格式为 JPEG，不是 PNG。",
        DRAW_BY_KEY["gem"](1), filename="gem_wrong_format.jpg", image_format="JPEG")
    opaque = Image.new("RGBA", (256, 256), (37, 43, 58, 255))
    opaque.alpha_composite(DRAW_BY_KEY["shield"](1))
    add("shield_opaque", "shield", "reject", "构造标签 reject：背景不含透明像素。", opaque)
    add("herb_corrupt", "herb", "reject", "构造标签 reject：文件损坏，不能正常解码。", corrupt=True)

    # Uncertain images are routed to review instead of forcing a guessed category.
    for key, category, variant in [("sword", "剑", 2), ("potion", "药水", 3), ("gem", "宝石", 1)]:
        blurred = DRAW_BY_KEY[key](variant).filter(ImageFilter.GaussianBlur(radius=13))
        add(f"{key}_ambiguous_blur", key, "review",
            f"构造标签 review：图像严重模糊，无法可靠确认是否为{category}。", blurred)

    manifest = OUT / "manifest.csv"
    with manifest.open("w", encoding="utf-8-sig", newline="") as stream:
        fields = ["id", "image", "expected_category", "gold_label", "source", "license",
                  "annotation_method", "notes"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)
    if len(records) != 50:
        raise RuntimeError(f"Expected 50 samples, generated {len(records)}")
    print(f"Generated {len(records)} samples: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
