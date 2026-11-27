"""Prepare standalone photos for a hosted FASHN demo with on-demand CPU models."""

import uuid
from datetime import datetime, timezone

import cv2
import numpy as np

from . import imaging
from .config import HIJAB_STYLES, WARDROBE_CATEGORIES
from .errors import InvalidCategoryError, InvalidStyleError
from .pipeline import TwinResult
from .hosted_garment_parser import garment_mask
from .hosted_twin_cutout import foreground_mask
from .wardrobe import WardrobeResult


def _remove_background(image, settings):
    alpha = foreground_mask(image, settings.rembg_model)
    return imaging.composite_on_white(np.dstack((image, alpha)))


def _prepare(raw, settings, min_short, min_long, *, category=None, cut_out_person=False):
    imaging.validate_bytes(raw, settings.max_upload_bytes)
    image = imaging.load_and_fix_orientation(raw, settings.max_pixels, settings.max_decode_side)
    imaging.validate_resolution(image, min_short, min_long)
    extracted = False
    if category is not None:
        # Scale before segmentation to bound both processing time and memory.
        height, width = image.shape[:2]
        scale = min(1.0, max(settings.target_width, settings.target_height) / max(height, width))
        if scale < 1.0:
            image = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))),
                               interpolation=cv2.INTER_AREA)
        mask = garment_mask(image, category, 0.002)
        if mask is None:
            image = _remove_background(image, settings)
        else:
            x, y, width, height = cv2.boundingRect(mask)
            garment = image[y:y + height, x:x + width]
            alpha = mask[y:y + height, x:x + width]
            image = imaging.composite_on_white(np.dstack((garment, alpha)))
            extracted = True
    image = imaging.resize_and_pad(image, settings.target_width, settings.target_height)
    if cut_out_person:
        image = _remove_background(image, settings)
    return imaging.encode_jpeg(image), {
        "status": "ready",
        "imageWidth": settings.target_width,
        "imageHeight": settings.target_height,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        **({"garmentExtracted": extracted} if category is not None else {}),
    }


def create_hosted_twin(raw, uid, *, store, settings):
    jpg, metadata = _prepare(
        raw, settings, settings.min_short_side, settings.min_long_side, cut_out_person=True,
    )
    twin_id = uuid.uuid4().hex
    metadata.update(twinId=twin_id, uid=uid, hijabAnalyzer="none")
    artifacts = store.save(
        uid, twin_id, original=raw, original_ext=imaging.sniff_extension(raw),
        processed_jpg=jpg, landmarks=[], hijab_mask_png=None, metadata=metadata,
    )
    return TwinResult(twin_id, metadata, [], jpg, artifacts)


def create_hosted_wardrobe_item(raw, uid, category, style, *, store, settings):
    if category not in WARDROBE_CATEGORIES:
        raise InvalidCategoryError(f"Unknown category {category!r}.")
    if category == "Hijab" and style not in HIJAB_STYLES:
        raise InvalidStyleError("Choose a supported hijab style.")
    jpg, metadata = _prepare(
        raw, settings, settings.min_garment_side, settings.min_garment_side,
        category=category,
    )
    item_id = uuid.uuid4().hex
    metadata.update(
        itemId=item_id, uid=uid, category=category,
        style=style if category == "Hijab" else None,
    )
    artifacts = store.save(
        uid, item_id, original=raw, original_ext=imaging.sniff_extension(raw),
        processed_jpg=jpg, mask_png=None, metadata=metadata,
    )
    return WardrobeResult(item_id, metadata, jpg, artifacts)
