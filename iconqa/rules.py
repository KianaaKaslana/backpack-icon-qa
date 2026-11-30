"""Deterministic image-file checks; no network access is used here."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError


@dataclass
class RuleResult:
    name: str
    passed: bool
    detail: str


@dataclass
class ImageInspection:
    path: str
    decoded: bool
    detected_format: str | None
    width: int | None
    height: int | None
    has_transparency: bool | None
    has_visible_foreground: bool | None
    status: str
    rules: list[RuleResult]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["rules"] = [asdict(rule) for rule in self.rules]
        return data


def inspect_image(path: str | Path, expected_size: tuple[int, int] = (256, 256)) -> ImageInspection:
    """Decode an image and check format, dimensions, transparent and visible pixels."""
    image_path = Path(path)
    rules: list[RuleResult] = []
    try:
        # verify() catches truncation/corruption, then reopen for pixel inspection.
        with Image.open(image_path) as probe:
            detected_format = probe.format
            probe.verify()
        with Image.open(image_path) as source:
            width, height = source.size
            rgba = source.convert("RGBA")
            alpha = rgba.getchannel("A")
            alpha_min, alpha_max = alpha.getextrema()
        decoded = True
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        message = f"无法正常解码：{type(exc).__name__}: {exc}"
        rules.append(RuleResult("decode", False, message))
        rules.extend([
            RuleResult("format_png", False, "图片未能解码，无法确认实际格式。"),
            RuleResult("dimensions", False, "图片未能解码，无法检查尺寸。"),
            RuleResult("transparent_background", False, "图片未能解码，无法检查透明像素。"),
            RuleResult("visible_foreground", False, "图片未能解码，无法检查可见前景。"),
        ])
        return ImageInspection(str(image_path), False, None, None, None, None, None, "不通过", rules)

    rules.append(RuleResult("decode", True, "图片可正常解码。"))
    format_ok = detected_format == "PNG"
    rules.append(RuleResult("format_png", format_ok,
                            f"实际格式为 {detected_format or '未知'}。" if format_ok else
                            f"要求 PNG，检测到实际格式 {detected_format or '未知'}。"))
    size_ok = (width, height) == expected_size
    rules.append(RuleResult("dimensions", size_ok,
                            f"尺寸为 {width}×{height}。" if size_ok else
                            f"要求 {expected_size[0]}×{expected_size[1]}，实际为 {width}×{height}。"))
    transparency_ok = alpha_min == 0
    rules.append(RuleResult("transparent_background", transparency_ok,
                            "至少有一个完全透明像素（alpha=0）。" if transparency_ok else
                            f"未找到完全透明像素（alpha 最小值为 {alpha_min}）；背景可能不透明。"))
    foreground_ok = alpha_max > 0
    rules.append(RuleResult("visible_foreground", foreground_ok,
                            "至少有一个可见像素（alpha>0）。" if foreground_ok else
                            "所有像素完全透明（alpha 全为 0），没有可见前景。"))
    status = "通过" if all(rule.passed for rule in rules) else "不通过"
    return ImageInspection(str(image_path), decoded, detected_format, width, height,
                           transparency_ok, foreground_ok, status, rules)
