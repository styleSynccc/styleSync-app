"""Download the CPU garment parser during the Render build."""

from pathlib import Path
from urllib.request import urlretrieve

MODEL_URL = (
    "https://huggingface.co/Xenova/segformer_b2_clothes/resolve/b5ddd0f/"
    "onnx/model_quantized.onnx"
)

if __name__ == "__main__":
    model = Path(__file__).resolve().parent / "models" / "closet-parser.onnx"
    model.parent.mkdir(exist_ok=True)
    temporary = model.with_suffix(".part")
    urlretrieve(MODEL_URL, temporary)
    temporary.replace(model)
