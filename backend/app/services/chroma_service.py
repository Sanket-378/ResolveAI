"""Persistent ChromaDB storage and semantic retrieval."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from app.core.config import Settings, get_settings
from app.services.document_processing_service import DocumentProcessingService, ProcessedPdf
from app.services.embedding_service import get_embedding_dimension, get_embeddings


COLLECTION_NAME = "resolveai_knowledge_base"
INDEX_METADATA_FILENAME = "index_metadata.json"
INDEX_SCHEMA_VERSION = 2


@lru_cache(maxsize=8)
def _persistent_client(path: str):
    return chromadb.PersistentClient(path=path)


@lru_cache(maxsize=8)
def _database_lock(path: str) -> RLock:
    return RLock()


@dataclass(frozen=True)
class RetrievedChunk:
    source_id: str
    text: str
    title: str
    filename: str
    category: str
    page_number: int
    fictional: bool
    source_references: tuple[str, ...]
    distance: float | None
    similarity: float | None
    document_id: str = ""


class ChromaService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.settings.chroma_db_path.mkdir(parents=True, exist_ok=True)
        self._vector_store: Chroma | None = None
        self._bm25: BM25Okapi | None = None
        self._bm25_chunks: list[tuple[Document, dict[str, Any]]] = []

    def _client(self):
        return _persistent_client(str(self.settings.chroma_db_path))

    def _collection(self):
        return self._client().get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def vector_store(self) -> Chroma:
        if self._vector_store is None:
            self._vector_store = Chroma(
                client=self._client(),
                collection_name=COLLECTION_NAME,
                embedding_function=get_embeddings(self.settings),
                collection_metadata={"hnsw:space": "cosine"},
            )
        return self._vector_store

    def count(self) -> int:
        return self._collection().count()

    def stats(self) -> dict[str, Any]:
        with _database_lock(str(self.settings.chroma_db_path)):
            collection = self._collection()
            metadata = self._read_index_metadata()
            count = collection.count()
            return {
                "status": "indexed" if count else "empty",
                "document_count": int(metadata.get("document_count", 0)),
                "chunk_count": count,
                "embedding_model": self.settings.embedding_model,
                "embedding_dimensions": metadata.get("embedding_dimensions"),
                "collection_name": COLLECTION_NAME,
                "distance_metric": "cosine",
                "database_path": str(self.settings.chroma_db_path),
                "last_indexed_at": metadata.get("last_indexed_at"),
            }

    def list_documents(self) -> list[dict[str, Any]]:
        with _database_lock(str(self.settings.chroma_db_path)):
            metadata = self._read_index_metadata()
            if metadata.get("documents"):
                return metadata["documents"]
            return []

    def index(self, documents: list[ProcessedPdf], issues: list[dict[str, str]]) -> dict[str, Any]:
        return self.rebuild(iter(documents), issues)

    def rebuild(self, documents: Any, issues: list[dict[str, str]]) -> dict[str, Any]:
        """Rebuild incrementally so only one PDF's chunks need embedding at once."""
        with _database_lock(str(self.settings.chroma_db_path)):
            existing_ids = set(self._collection().get(include=[]).get("ids", []))
            if existing_ids:
                self._collection().delete(ids=list(existing_ids))

            self._invalidate_bm25()

            indexed_documents = []
            chunk_count = 0
            for document in documents:
                chunks = list(document.chunks)
                if chunks:
                    self.vector_store().add_documents(chunks, ids=[chunk.metadata["chunk_id"] for chunk in chunks])
                chunk_count += len(chunks)
                indexed_documents.append({
                    "document_id": document.document_id,
                    "filename": document.filename,
                    "title": document.title,
                    "category": document.category,
                    "fictional": document.fictional,
                    "source_references": list(document.source_references),
                    "fingerprint": document.fingerprint,
                    "chunk_count": len(chunks),
                })
            index_metadata = {
                "schema_version": INDEX_SCHEMA_VERSION,
                "document_count": len(indexed_documents),
                "chunk_count": chunk_count,
                "embedding_model": self.settings.embedding_model,
                "embedding_dimensions": get_embedding_dimension(self.settings),
                "documents": indexed_documents,
                "issues": issues,
                "last_indexed_at": datetime.now(timezone.utc).isoformat(),
            }
            self._write_index_metadata(index_metadata)
            return self.stats()

    def retrieve(self, query: str, k: int | None = None) -> list[RetrievedChunk]:
        """Retrieve with hybrid semantic + lexical search and RRF fusion.

        Chroma returns cosine distance (lower is better). BM25 returns a lexical
        relevance score (higher is better). RRF combines only rank positions,
        so the two score scales are never mixed.
        """
        with _database_lock(str(self.settings.chroma_db_path)):
            if self.count() == 0:
                return []
            limit = min(k or self.settings.retrieval_k, self.count())
            candidate_limit = min(max(self.settings.semantic_candidates, self.settings.bm25_candidates), self.count())
            semantic = self.vector_store().similarity_search_with_score(query, k=candidate_limit)
            bm25 = self._bm25_results(query, candidate_limit)
            semantic_by_id = {str(document.metadata["chunk_id"]): (document, float(distance)) for document, distance in semantic}
            bm25_by_id = {item[0]: item for item in bm25}
            fused: dict[str, float] = {}
            for rank, (document, distance) in enumerate(semantic, start=1):
                source_id = str(document.metadata["chunk_id"])
                if distance <= self.settings.rag_max_distance:
                    fused[source_id] = fused.get(source_id, 0.0) + self.settings.semantic_weight / (self.settings.rrf_k + rank)
            for rank, (source_id, _document, _score) in enumerate(bm25, start=1):
                fused[source_id] = fused.get(source_id, 0.0) + self.settings.bm25_weight / (self.settings.rrf_k + rank)

            ranked_ids = sorted(fused, key=lambda source_id: (-fused[source_id], source_id))[:limit]
            chunks: list[RetrievedChunk] = []
            for source_id in ranked_ids:
                result = semantic_by_id.get(source_id)
                if result is None:
                    result = (bm25_by_id[source_id][1], None)
                chunks.append(self._to_retrieved_chunk(result))
            return chunks

    def retrieve_semantic_only(self, query: str, k: int | None = None) -> list[RetrievedChunk]:
        """Baseline semantic retrieval used by the offline evaluation script."""
        with _database_lock(str(self.settings.chroma_db_path)):
            if self.count() == 0:
                return []
            results = self.vector_store().similarity_search_with_score(query, k=min(k or self.settings.retrieval_k, self.count()))
            return [self._to_retrieved_chunk((document, float(distance))) for document, distance in results if float(distance) <= self.settings.rag_max_distance]

    def _bm25_results(self, query: str, limit: int) -> list[tuple[str, Document, float]]:
        self._ensure_bm25()
        if not self._bm25_chunks:
            return []
        query_terms = set(_tokenize(query))
        if not query_terms:
            return []
        scores = self._bm25.get_scores(list(query_terms))
        ranked = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))
        searchable_terms = [_tokenize(self._bm25_chunks[i][0].page_content + " " + str(self._bm25_chunks[i][1].get("document_title", ""))) for i in range(len(scores))]
        # For multi-term queries, require two meaningful terms to occur in the
        # chunk. This prevents one incidental word such as "travel" from
        # turning an unrelated policy chunk into evidence without requiring
        # every synonym in a natural-language question to match lexically.
        minimum_overlap = 2 if len(query_terms) >= 2 else 1
        return [
            (str(self._bm25_chunks[i][1]["chunk_id"]), self._bm25_chunks[i][0], float(scores[i]))
            for i in ranked[:limit]
            if float(scores[i]) > 0.0
            and len(query_terms.intersection(searchable_terms[i])) >= minimum_overlap
        ]

    def _ensure_bm25(self) -> None:
        if self._bm25 is not None:
            return
        data = self._collection().get(include=["documents", "metadatas"])
        self._bm25_chunks = []
        corpus = []
        for text, metadata in zip(data.get("documents", []), data.get("metadatas", [])):
            metadata = metadata or {}
            searchable = " ".join([
                str(metadata.get("document_title", "")),
                str(metadata.get("category", "")),
                str(text or ""),
            ])
            document = Document(page_content=str(text or ""), metadata=metadata)
            self._bm25_chunks.append((document, metadata))
            corpus.append(_tokenize(searchable))
        self._bm25 = BM25Okapi(corpus) if corpus else BM25Okapi([[]])

    def _invalidate_bm25(self) -> None:
        self._bm25 = None
        self._bm25_chunks = []

    @staticmethod
    def _to_retrieved_chunk(result: tuple[Document, float | None]) -> RetrievedChunk:
        document, distance = result
        metadata = document.metadata
        try:
            references = tuple(json.loads(metadata.get("source_references", "[]")))
        except (json.JSONDecodeError, TypeError):
            references = ()
        return RetrievedChunk(
            source_id=str(metadata["chunk_id"]),
            text=document.page_content,
            title=str(metadata.get("document_title", "Unknown document")),
            filename=str(metadata.get("document_filename", "")),
            category=str(metadata.get("category", "unknown")),
            page_number=int(metadata.get("page_number", 0)),
            fictional=bool(metadata.get("fictional", False)),
            source_references=references,
            distance=None if distance is None else float(distance),
            similarity=None if distance is None else max(0.0, 1.0 - float(distance)),
            document_id=str(metadata.get("document_id", "")),
        )

    def _read_index_metadata(self) -> dict[str, Any]:
        path = self.settings.chroma_db_path / INDEX_METADATA_FILENAME
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _write_index_metadata(self, metadata: dict[str, Any]) -> None:
        path = self.settings.chroma_db_path / INDEX_METADATA_FILENAME
        temporary_path = path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        temporary_path.replace(path)


def _tokenize(value: str) -> list[str]:
    """Small stable tokenizer for BM25; keeps SLA terms and numbers searchable."""
    stopwords = {
        "a", "an", "and", "are", "can", "company", "do", "for", "how", "i", "in", "is", "it", "my",
        "of", "on", "or", "our", "the", "their", "this", "to", "what", "when", "where", "which", "with",
        "you", "your", "s", "policy",
    }
    return [token for token in re.findall(r"[a-z0-9]+", value.lower()) if token not in stopwords]

