from __future__ import annotations

from PIL import Image, ImageDraw


_NATIVE_DRAW_MODES = frozenset(
    {
        "1",
        "L",
        "LA",
        "I",
        "F",
        "I;16",
        "I;16B",
        "I;16L",
        "I;16N",
        "I;16S",
        "RGB",
        "RGBA",
        "CMYK",
    }
)


def rectangle_box(rectangle: dict) -> tuple[int, int, int, int]:
    x = int(rectangle["x"])
    y = int(rectangle["y"])
    width = int(rectangle["width"])
    height = int(rectangle["height"])

    return (
        x,
        y,
        x + width,
        y + height,
    )


def _prepare_image_for_drawing(image: Image.Image) -> Image.Image:
    """Copy pixels in a mode that supports a reliably opaque black rectangle."""
    if image.mode == "P":
        target_mode = "RGBA" if "transparency" in image.info else "RGB"
        return image.convert(target_mode)

    if image.mode in _NATIVE_DRAW_MODES:
        return image.copy()

    return image.convert("RGB")


def _black_fill(image: Image.Image) -> int | float | tuple[int, ...]:
    if image.mode in {
        "1",
        "L",
        "I",
        "I;16",
        "I;16B",
        "I;16L",
        "I;16N",
        "I;16S",
    }:
        return 0

    if image.mode == "F":
        return 0.0

    if image.mode == "LA":
        return (0, 255)

    if image.mode == "RGBA":
        return (0, 0, 0, 255)

    if image.mode == "CMYK":
        return (0, 0, 0, 255)

    return (0, 0, 0)


def apply_black_rectangles(
    image: Image.Image,
    rectangles: list[dict] | None,
) -> Image.Image:
    """Apply censoring rectangles while preserving native grayscale bit depth."""
    output = _prepare_image_for_drawing(image)

    if not rectangles:
        return output

    draw = ImageDraw.Draw(output)
    fill = _black_fill(output)

    for rectangle in rectangles:
        draw.rectangle(
            rectangle_box(rectangle),
            fill=fill,
        )

    return output
