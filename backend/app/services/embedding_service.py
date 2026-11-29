"""Small, CPU-only ONNX embeddings shared by indexing and retrieval."""

from __future__ import annotations

from pathlib import Path
from threading import RLock
from typing import Iterable

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from app.core.config import Settings, get_settings

_MODEL_LOCK = RLock()
_MODELS: dict[str, "OnnxEmbeddingModel"] = {}


class OnnxEmbeddingModel:
    """MiniLM tokenization, attention-masked mean pooling, and L2 normalization."""

    dimension = 384

    def __init__(self, model_dir: Path):
        self.model_dir = model_dir
        model_path = model_dir / "model_quantized.onnx"
        tokenizer_path = model_dir / "tokenizer.json"
        if not model_path.exists() or not tokenizer_path.exists():
            raise FileNotFoundError(
                f"Embedding model is incomplete at {model_dir}; run scripts/download_embedding_model.py."
            )
        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self.session = ort.InferenceSession(
            str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.input_names = {item.name for item in self.session.get_inputs()}
        if "input_ids" not in self.input_names or "attention_mask" not in self.input_names:
            raise ValueError(f"ONNX model is missing required transformer inputs: {sorted(self.input_names)}")

    def _encode(self, texts: list[str]) -> dict[str, np.ndarray]:
        encoded = self.tokenizer.encode_batch(texts)
        values = {
            "input_ids": np.asarray([item.ids for item in encoded], dtype=np.int64),
            "attention_mask": np.asarray([item.attention_mask for item in encoded], dtype=np.int64),
            "token_type_ids": np.asarray([item.type_ids for item in encoded], dtype=np.int64),
        }
        return {key: value for key, value in values.items() if key in self.input_names}

    def embed_documents(self, texts: Iterable[str]) -> list[list[float]]:
        values = list(texts)
        result: list[list[float]] = []
        for start in range(0, len(values), 8):
            inputs = self._encode(values[start : start + 8])
            hidden = self.session.run(None, inputs)[0]
            mask = inputs["attention_mask"].astype(np.float32)[..., None]
            pooled = (hidden.astype(np.float32) * mask).sum(axis=1) / np.clip(mask.sum(axis=1), 1e-9, None)
            normalized = pooled / np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12, None)
            if normalized.shape[1] != self.dimension:
                raise ValueError(f"Expected {self.dimension}-dimensional embeddings, got {normalized.shape[1]}")
            result.extend(normalized.astype(np.float32).tolist())
        return result

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def get_embedding_model(model_name: str, device: str = "cpu") -> OnnxEmbeddingModel:
    if device != "cpu":
        raise ValueError("Only CPU embeddings are supported in production.")
    model_dir = Path(model_name)
    if not model_dir.is_absolute():
        model_dir = Path(__file__).resolve().parents[2] / model_dir
    key = str(model_dir.resolve())
    with _MODEL_LOCK:
        if key not in _MODELS:
            _MODELS[key] = OnnxEmbeddingModel(model_dir)
        return _MODELS[key]


def get_embeddings(settings: Settings | None = None) -> OnnxEmbeddingModel:
    active_settings = settings or get_settings()
    return get_embedding_model(active_settings.embedding_model)


def get_embedding_dimension(settings: Settings | None = None) -> int:
    return get_embeddings(settings).dimension
