"""CPU garment segmentation for hosted closet uploads."""

from pathlib import Path
from threading import Lock

import cv2
import numpy as np

from .errors import GarmentExtractionError, NoBodyError, NoGarmentError

_CLASSES = {
    "Tops": (4,), "Pants": (6,), "Skirts": (5,), "Shoes": (9, 10),
    "Accessories": (1, 3, 8, 16, 17), "Hijab": (17,),
}
_BODY = (2, 11, 12, 13, 14, 15)
_lock = Lock()
_session = None


def _parse(image):
    global _session
    with _lock:
        try:
            if _session is None:
                import onnxruntime

                options = onnxruntime.SessionOptions()
                options.intra_op_num_threads = 1
                options.inter_op_num_threads = 1
                options.enable_cpu_mem_arena = False
                options.enable_mem_pattern = False
                options.graph_optimization_level = onnxruntime.GraphOptimizationLevel.ORT_DISABLE_ALL
                model = Path(__file__).resolve().parents[1] / "models" / "closet-parser.onnx"
                _session = onnxruntime.InferenceSession(
                    str(model), sess_options=options, providers=["CPUExecutionProvider"],
                )
            model_input = _session.get_inputs()[0]
            input_height, input_width = model_input.shape[-2:]
            if any(isinstance(size, int) and size > 256 for size in (input_height, input_width)):
                raise GarmentExtractionError("The installed parser exceeds this server's image size limit.")
            height = input_height if isinstance(input_height, int) else 256
            width = input_width if isinstance(input_width, int) else 256
            rgb = cv2.resize(image, (width, height), interpolation=cv2.INTER_LINEAR)[:, :, ::-1]
            pixels = rgb.astype(np.float32) / 255.0
            pixels -= np.array([0.485, 0.456, 0.406], dtype=np.float32)
            pixels /= np.array([0.229, 0.224, 0.225], dtype=np.float32)
            tensor = np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])
            logits = _session.run(None, {model_input.name: tensor})[0][0]
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            raise GarmentExtractionError("Clothing extraction is temporarily unavailable.") from exc
    return np.argmax(logits, axis=0)


def _resize_mask(mask, image):
    height, width = image.shape[:2]
    coarse = cv2.resize(mask.astype(np.float32), (width, height), interpolation=cv2.INTER_LINEAR)
    guide = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    # Refine the mask boundary using edges in the original image.
    window = (15, 15)
    mean_guide = cv2.blur(guide, window)
    mean_mask = cv2.blur(coarse, window)
    variance = cv2.blur(guide * guide, window) - mean_guide * mean_guide
    covariance = cv2.blur(guide * coarse, window) - mean_guide * mean_mask
    slope = covariance / (np.maximum(variance, 0) + 0.004)
    intercept = mean_mask - slope * mean_guide
    refined = cv2.blur(slope, window) * guide + cv2.blur(intercept, window)
    refined[coarse == 0] = 0
    refined[coarse == 1] = 1
    return np.rint(np.clip(refined, 0, 1) * 255).astype(np.uint8)


def person_mask(image):
    labels = _parse(image)
    if np.isin(labels, _BODY).mean() < 0.005:
        raise NoBodyError("Use a clear full-body photo of one person.")
    return _resize_mask(labels != 0, image)


def garment_mask(image, category, minimum_ratio):
    labels = _parse(image)
    mask = np.isin(labels, _CLASSES[category])
    if mask.mean() >= minimum_ratio:
        return _resize_mask(mask, image)
    if np.isin(labels, _BODY).mean() >= 0.005:
        raise NoGarmentError(
            f"Could not isolate {category.lower()}. Use a clearer photo or photograph the item by itself."
        )
    return None
