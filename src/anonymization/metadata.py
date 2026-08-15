from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps

from src.anonymization.image_writer import safe_output_format, save_without_metadata


def inspect_image_metadata(image_path: str | Path) -> dict[str, str]:
    path = Path(image_path)

    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")

    with Image.open(path) as image:
        metadata = {
            "format": str(image.format),
            "mode": str(image.mode),
            "width": str(image.width),
            "height": str(image.height),
        }

        for key, value in image.info.items():
            metadata[str(key)] = str(value)

        exif = image.getexif()
        for key, value in exif.items():
            metadata[f"exif:{key}"] = str(value)

    return metadata


def preview_anonymized_metadata(image_path: str | Path) -> dict[str, str]:
    path = Path(image_path)

    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")

    with Image.open(path) as image:
        return {
            "format": str(image.format),
            "mode": str(image.mode),
            "width": str(image.width),
            "height": str(image.height),
        }


def remove_image_metadata(input_path: str | Path, output_path: str | Path) -> Path:
    """Write a metadata-free copy while preserving supported native pixel depth."""
    source = Path(input_path)
    destination = Path(output_path)

    if not source.exists():
        raise FileNotFoundError(f"Image not found: {source}")

    with Image.open(source) as source_image:
        source_format = source_image.format
        clean_pixels = ImageOps.exif_transpose(source_image)
        clean_pixels.load()

        save_without_metadata(
            clean_pixels,
            destination,
            safe_output_format(destination, source_format),
        )

    return destination
