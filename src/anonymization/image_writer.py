from __future__ import annotations

from pathlib import Path

from PIL import Image


JPEG_SAFE_MODES = frozenset({"L", "RGB", "CMYK"})


def safe_output_format(
    source: Path,
    image_format: str | None,
) -> str | None:
    suffix = source.suffix.lower()

    if suffix in {".jpg", ".jpeg"}:
        return "JPEG"

    if suffix in {".tif", ".tiff"}:
        return "TIFF"

    if suffix == ".png":
        return "PNG"

    return image_format


def _pixel_only_copy(
    image: Image.Image,
    image_format: str | None,
) -> Image.Image:
    """Copy image pixels while excluding source metadata from later saving."""
    if image.mode == "P" and "transparency" in image.info:
        clean_image = image.convert("RGBA")
    else:
        clean_image = image.copy()

    clean_image.info.clear()

    if image_format == "JPEG" and clean_image.mode not in JPEG_SAFE_MODES:
        clean_image = clean_image.convert("RGB")
        clean_image.info.clear()

    if image_format == "PNG" and clean_image.mode == "CMYK":
        clean_image = clean_image.convert("RGB")
        clean_image.info.clear()

    return clean_image


def save_without_metadata(
    image: Image.Image,
    destination: Path,
    image_format: str | None,
) -> None:
    """Save image pixels without carrying identifying source metadata."""
    destination.parent.mkdir(parents=True, exist_ok=True)

    clean_image = _pixel_only_copy(image, image_format)
    save_kwargs: dict = {}

    if image_format == "JPEG":
        save_kwargs["quality"] = 95
        save_kwargs["optimize"] = True

    elif image_format == "PNG":
        save_kwargs["optimize"] = True

    elif image_format == "TIFF":
        save_kwargs["compression"] = "raw"

    clean_image.save(
        destination,
        format=image_format,
        **save_kwargs,
    )
