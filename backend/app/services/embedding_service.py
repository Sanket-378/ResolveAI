"""Lazy, cached local embeddings for ingestion and retrieval."""

from __future__ import annotations

from threading import RLock

from langchain_huggingface import HuggingFaceEmbeddings

from app.core.config import Settings, get_settings


_MODEL_LOCK = RLock()
_MODELS: dict[tuple[str, str], HuggingFaceEmbeddings] = {}


def get_embedding_model(model_name: str, device: str = "cpu") -> HuggingFaceEmbeddings:
    key = (model_name, device)
    with _MODEL_LOCK:
        if key not in _MODELS:
            _MODELS[key] = HuggingFaceEmbeddings(
                model_name=model_name,
                model_kwargs={"device": device},
                encode_kwargs={"normalize_embeddings": True},
            )
        return _MODELS[key]


def get_embeddings(settings: Settings | None = None) -> HuggingFaceEmbeddings:
    active_settings = settings or get_settings()
    return get_embedding_model(active_settings.embedding_model)


def get_embedding_dimension(settings: Settings | None = None) -> int:
    embeddings = get_embeddings(settings)
    client = getattr(embeddings, "client", None)
    dimension = client.get_sentence_embedding_dimension() if client is not None else None
    if dimension is None:
        dimension = len(embeddings.embed_query("ResolveAI embedding dimension probe"))
    return int(dimension)

