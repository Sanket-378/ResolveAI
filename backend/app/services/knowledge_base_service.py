"""Deployment-safe initialization for the immutable local knowledge base."""

from __future__ import annotations

import logging

from app.core.config import Settings, get_settings
from app.services.chroma_service import ChromaService
from app.services.document_processing_service import DocumentProcessingService


logger = logging.getLogger("resolveai.knowledge_base")


def ensure_knowledge_base(settings: Settings | None = None) -> dict:
    """Build the local index only when no usable Chroma index exists.

    Render's free filesystem is ephemeral, so a restart may remove generated
    Chroma files. The committed PDFs are the source of truth; indexing is
    deterministic and uses the existing embedding/RRF pipeline.
    """
    selected = settings or get_settings()
    chroma = ChromaService(selected)
    current = chroma.stats()
    if current.get("status") == "indexed" and current.get("document_count", 0) > 0 and current.get("chunk_count", 0) > 0:
        return current

    processor = DocumentProcessingService(selected)
    pdfs = processor.discover_pdfs()
    if not pdfs:
        logger.warning("knowledge_base_unavailable path=%s reason=no_pdfs", selected.knowledge_base_path)
        return current

    documents, processing_issues = processor.process_all()
    issues = [{"filename": issue.filename, "message": issue.message} for issue in processing_issues]
    if not documents:
        logger.warning("knowledge_base_unavailable path=%s reason=pdf_processing_failed issues=%s", selected.knowledge_base_path, len(issues))
        return current

    rebuilt = chroma.index(documents, issues)
    logger.info("knowledge_base_indexed documents=%s chunks=%s dimensions=%s issues=%s", rebuilt.get("document_count"), rebuilt.get("chunk_count"), rebuilt.get("embedding_dimensions"), len(issues))
    return rebuilt
