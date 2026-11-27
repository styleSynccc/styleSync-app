"""Download the CPU image models during the Render build."""

from pathlib import Path
from urllib.request import urlretrieve

MODEL_URL = (
    "https://huggingface.co/Xenova/segformer_b2_clothes/resolve/b5ddd0f/"
    "onnx/model_quantized.onnx"
)

def download(filename, url):
    model = Path(__file__).resolve().parent / "models" / filename
    model.parent.mkdir(exist_ok=True)
    temporary = model.with_suffix(".part")
    urlretrieve(url, temporary)
    temporary.replace(model)


if __name__ == "__main__":
    download("closet-parser.onnx", MODEL_URL)
    download(
        "isnet-general-use.onnx",
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx",
    )
