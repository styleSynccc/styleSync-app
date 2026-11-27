"""Prepare standalone photos for a hosted FASHN demo without local ML models."""

import uuid
from datetime import datetime, timezone

from . import imaging
from .config import HIJAB_STYLES, WARDROBE_CATEGORIES
from .errors import InvalidCategoryError, InvalidStyleError
from .pipeline import TwinResult
from .wardrobe import WardrobeResult


def _prepare(raw, settings, min_short, min_long):
    imaging.validate_bytes(raw, settings.max_upload_bytes)
    image = imaging.load_and_fix_orientation(raw, settings.max_pixels, settings.max_decode_side)
    imaging.validate_resolution(image, min_short, min_long)
    image = imaging.resize_and_pad(image, settings.target_width, settings.target_height)
    return imaging.encode_jpeg(image), {
        "status": "ready",
        "imageWidth": settings.target_width,
        "imageHeight": settings.target_height,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }


def create_hosted_twin(raw, uid, *, store, settings):
    jpg, metadata = _prepare(raw, settings, settings.min_short_side, settings.min_long_side)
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
    jpg, metadata = _prepare(raw, settings, settings.min_garment_side, settings.min_garment_side)
    item_id = uuid.uuid4().hex
    metadata.update(
        itemId=item_id, uid=uid, category=category,
        style=style if category == "Hijab" else None, garmentExtracted=False,
    )
    artifacts = store.save(
        uid, item_id, original=raw, original_ext=imaging.sniff_extension(raw),
        processed_jpg=jpg, mask_png=None, metadata=metadata,
    )
    return WardrobeResult(item_id, metadata, jpg, artifacts)
