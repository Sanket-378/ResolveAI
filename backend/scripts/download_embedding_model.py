"""Download the pinned INT8 ONNX MiniLM artifact used in production."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.embedding_service import OnnxEmbeddingModel


MODEL_DIR = BACKEND_ROOT / os.getenv("EMBEDDING_MODEL", "models/all-MiniLM-L6-v2-int8")
REPO_ID = os.getenv("EMBEDDING_MODEL_REPO", "Xenova/all-MiniLM-L6-v2")
FILES = ("onnx/model_quantized.onnx", "tokenizer.json")


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for filename in FILES:
        target = MODEL_DIR / Path(filename).name
        if target.exists():
            continue
        downloaded = hf_hub_download(repo_id=REPO_ID, filename=filename)
        target.write_bytes(Path(downloaded).read_bytes())
    model = OnnxEmbeddingModel(MODEL_DIR)
    vector = model.embed_query("ResolveAI embedding compatibility check")
    if len(vector) != 384:
        raise RuntimeError(f"Expected 384 dimensions, got {len(vector)}")
    print(f"embedding_model_ready path={MODEL_DIR} repo={REPO_ID} dimensions={len(vector)}")


if __name__ == "__main__":
    main()
