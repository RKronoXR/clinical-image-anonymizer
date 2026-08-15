from __future__ import annotations

import numpy as np
from PIL import Image


DEFAULT_LOWER_PERCENTILE = 0.5
DEFAULT_UPPER_PERCENTILE = 99.5

_HIGH_DYNAMIC_RANGE_MODES = frozenset(
    {
        "F",
        "I",
        "I;16",
        "I;16B",
        "I;16L",
        "I;16N",
        "I;16S",
    }
)


def _requires_display_normalization(image: Image.Image) -> bool:
    """Return whether direct RGB conversion would clip the image dynamic range."""
    if image.mode in _HIGH_DYNAMIC_RANGE_MODES:
        return True

    array = np.asarray(image)
    return array.dtype.kind == "f" or array.dtype.itemsize > 1


def normalize_to_uint8(
    array: np.ndarray,
    lower_percentile: float = DEFAULT_LOWER_PERCENTILE,
    upper_percentile: float = DEFAULT_UPPER_PERCENTILE,
) -> np.ndarray:
    """Window numeric image data into uint8 for display without changing source pixels."""
    if not 0.0 <= lower_percentile < upper_percentile <= 100.0:
        raise ValueError(
            "Percentiles must satisfy 0 <= lower < upper <= 100."
        )

    values = np.asarray(array)
    if values.size == 0:
        raise ValueError("Cannot normalize an empty image array.")

    numeric = values.astype(np.float64, copy=False)
    finite_mask = np.isfinite(numeric)

    if not finite_mask.any():
        return np.zeros(values.shape, dtype=np.uint8)

    finite_values = numeric[finite_mask]
    lower, upper = np.percentile(
        finite_values,
        [lower_percentile, upper_percentile],
    )

    if not np.isfinite(lower) or not np.isfinite(upper) or upper <= lower:
        lower = float(finite_values.min())
        upper = float(finite_values.max())

    if upper <= lower:
        fill_value = 0 if upper <= 0 else 255
        output = np.full(values.shape, fill_value, dtype=np.uint8)
        output[~finite_mask] = 0
        return output

    scaled = (numeric - lower) * (255.0 / (upper - lower))
    scaled = np.clip(scaled, 0.0, 255.0)
    scaled[~finite_mask] = 0.0
    return np.rint(scaled).astype(np.uint8)


def image_to_display_rgb(image: Image.Image) -> Image.Image:
    """Create an RGB preview while preserving useful contrast in 16-bit images."""
    if not _requires_display_normalization(image):
        return image.convert("RGB")

    array = np.asarray(image)

    if array.ndim == 2:
        return Image.fromarray(normalize_to_uint8(array)).convert("RGB")

    if array.ndim == 3 and array.shape[2] in {1, 3, 4}:
        if array.shape[2] == 1:
            gray = normalize_to_uint8(array[..., 0])
            return Image.fromarray(gray).convert("RGB")

        rgb = normalize_to_uint8(array[..., :3])
        return Image.fromarray(rgb)

    # Defensive fallback for an uncommon Pillow mode or array layout.
    return image.convert("RGB")
