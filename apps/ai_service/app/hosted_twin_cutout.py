"""Soft foreground matte for full-body twin photos."""

from pathlib import Path
from threading import Lock

import cv2
import numpy as np

from .errors import BackgroundRemovalError

_lock = Lock()
_session = None


def person_mask(image):
    global _session
    with _lock:
        try:
            import onnxruntime

            if _session is None:
                options = onnxruntime.SessionOptions()
                options.intra_op_num_threads = 1
                options.inter_op_num_threads = 1
                options.enable_cpu_mem_arena = False
                options.enable_mem_pattern = False
                model = Path(__file__).resolve().parents[1] / "models" / "u2netp.onnx"
                _session = onnxruntime.InferenceSession(
                    str(model), sess_options=options, providers=["CPUExecutionProvider"],
                )
            rgb = cv2.resize(image, (320, 320), interpolation=cv2.INTER_LINEAR)[:, :, ::-1]
            pixels = rgb.astype(np.float32) / max(1, int(rgb.max()))
            pixels -= np.array([0.485, 0.456, 0.406], dtype=np.float32)
            pixels /= np.array([0.229, 0.224, 0.225], dtype=np.float32)
            tensor = np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])
            matte = _session.run(
                [_session.get_outputs()[0].name], {_session.get_inputs()[0].name: tensor},
            )[0][0, 0]
        except Exception as exc:
            raise BackgroundRemovalError("Twin background removal failed. Please try again.") from exc

    low, high = float(matte.min()), float(matte.max())
    if not np.isfinite(matte).all() or high - low < 0.01:
        raise BackgroundRemovalError("Could not separate the person from the background.")
    height, width = image.shape[:2]
    alpha = cv2.resize((matte - low) / (high - low), (width, height), interpolation=cv2.INTER_CUBIC)
    return np.rint(np.clip(alpha, 0, 1) * 255).astype(np.uint8)
