"""Run rembg with StyleSync's original background-removal model on demand."""

import os
from pathlib import Path
from threading import Lock

import cv2
import numpy as np
from PIL import Image

from .errors import BackgroundRemovalError

_lock = Lock()
_session = None


def foreground_mask(image, model_name):
    global _session
    with _lock:
        try:
            model_dir = Path(__file__).resolve().parents[1] / "models"
            os.environ.setdefault("REMBG_HOME", str(model_dir))
            os.environ.setdefault("U2NET_HOME", str(model_dir))
            os.environ.setdefault("OMP_NUM_THREADS", "1")
            from rembg import new_session, remove

            if _session is None:
                _session = new_session(model_name, providers=["CPUExecutionProvider"])
            source = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
            mask = np.asarray(remove(source, session=_session, only_mask=True))
        except Exception as exc:
            raise BackgroundRemovalError("Background removal failed. Please try again.") from exc
    if mask.shape != image.shape[:2] or not np.any(mask > 127):
        raise BackgroundRemovalError("Could not separate the subject from the background.")
    return mask
