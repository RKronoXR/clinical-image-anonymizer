from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, TiffImagePlugin

from src.anonymization.export import export_anonymized_images
from src.anonymization.metadata import remove_image_metadata
from src.anonymization.rectangle_draw import apply_black_rectangles
from src.anonymization.rectangle_filter import ALL_IMAGES_FILENAME
from src.webapp.preview_rendering import load_preview_image


def _create_16bit_tiff(path: Path, include_private_metadata: bool = False) -> np.ndarray:
    array = np.linspace(
        0,
        62_000,
        num=96 * 128,
        dtype=np.uint16,
    ).reshape(96, 128)

    image = Image.fromarray(array)

    if include_private_metadata:
        tiff_info = TiffImagePlugin.ImageFileDirectory_v2()
        tiff_info[270] = "Sensitive patient description"
        tiff_info[315] = "Sensitive patient identifier"
        image.save(path, format="TIFF", compression="raw", tiffinfo=tiff_info)
    else:
        image.save(path, format="TIFF", compression="raw")

    return array


def test_16bit_tiff_preview_has_visible_dynamic_range(tmp_path: Path) -> None:
    source = tmp_path / "source.tif"
    _create_16bit_tiff(source)

    preview = load_preview_image(source)

    assert preview is not None
    assert preview.mode == "RGB"
    assert preview.size == (128, 96)

    preview_array = np.asarray(preview)
    assert preview_array.dtype == np.uint8
    assert int(preview_array.min()) == 0
    assert int(preview_array.max()) == 255
    assert np.unique(preview_array[..., 0]).size > 100


def test_8bit_preview_pixels_are_not_rescaled(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    original = np.zeros((20, 20, 3), dtype=np.uint8)
    original[..., 0] = 17
    original[..., 1] = 91
    original[..., 2] = 203
    Image.fromarray(original).save(source)

    preview = load_preview_image(source)

    assert preview is not None
    np.testing.assert_array_equal(np.asarray(preview), original)


def test_black_rectangles_preserve_16bit_mode_and_pixels() -> None:
    original = np.full((40, 50), 50_000, dtype=np.uint16)
    image = Image.fromarray(original)

    result = apply_black_rectangles(
        image,
        [{"x": 10, "y": 8, "width": 12, "height": 10}],
    )
    result_array = np.asarray(result)

    assert result.mode.startswith("I;16")
    assert result_array.dtype == np.uint16
    assert int(result_array[12, 15]) == 0
    assert int(result_array[2, 2]) == 50_000


def test_export_preserves_16bit_tiff_and_removes_private_tags(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.tif"
    original = _create_16bit_tiff(source, include_private_metadata=True)
    output_dir = tmp_path / "output"

    export_anonymized_images(
        image_paths=[source],
        output_dir=output_dir,
        rectangles=[
            {
                "filename": ALL_IMAGES_FILENAME,
                "x": 10,
                "y": 8,
                "width": 12,
                "height": 10,
            }
        ],
        workers=1,
    )

    destination = output_dir / "0001.tif"
    assert destination.exists()

    with Image.open(destination) as exported:
        exported_array = np.asarray(exported)
        assert exported.mode.startswith("I;16")
        assert exported_array.dtype == np.uint16
        assert 270 not in exported.tag_v2
        assert 315 not in exported.tag_v2

    assert int(exported_array[12, 15]) == 0
    assert int(exported_array[2, 2]) == int(original[2, 2])


def test_remove_metadata_preserves_16bit_tiff_pixels(tmp_path: Path) -> None:
    source = tmp_path / "source.tif"
    destination = tmp_path / "clean.tif"
    original = _create_16bit_tiff(source, include_private_metadata=True)

    remove_image_metadata(source, destination)

    with Image.open(destination) as clean:
        clean_array = np.asarray(clean)
        assert clean.mode.startswith("I;16")
        assert clean_array.dtype == np.uint16
        assert 270 not in clean.tag_v2
        assert 315 not in clean.tag_v2

    np.testing.assert_array_equal(clean_array, original)
