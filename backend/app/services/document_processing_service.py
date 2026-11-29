"""Discover PDFs, extract page text, and create deterministic RAG chunks."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import fitz
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class ProcessedPdf:
    document_id: str
    filename: str
    title: str
    category: str
    fictional: bool
    source_references: tuple[str, ...]
    fingerprint: str
    chunks: tuple[Document, ...]


@dataclass(frozen=True)
class ProcessingIssue:
    filename: str
    message: str


def _clean_text(value: str) -> str:
    lines = []
    for line in value.splitlines():
        cleaned = re.sub(r"[ \t]+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


def _title_from_text(text: str, fallback: str) -> str:
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if first_line and not first_line.startswith("Document ID:") and len(first_line) <= 120:
        return first_line
    return fallback.replace("_", " ").replace(".pdf", "")


class DocumentProcessingService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        if self.settings.chunk_overlap >= self.settings.chunk_size:
            raise ValueError("RAG_CHUNK_OVERLAP must be smaller than RAG_CHUNK_SIZE")
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )
        self.manifest = self._load_manifest()

    def _load_manifest(self) -> dict[str, dict]:
        path = self.settings.knowledge_base_path / "source_manifest.json"
        if not path.exists():
            return {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return {item["filename"]: item for item in raw.get("documents", [])}
        except (OSError, json.JSONDecodeError, KeyError, TypeError):
            return {}

    def discover_pdfs(self) -> list[Path]:
        return sorted(self.settings.knowledge_base_path.rglob("*.pdf"))

    def process_pdf(self, pdf_path: Path) -> ProcessedPdf:
        relative = pdf_path.relative_to(self.settings.knowledge_base_path)
        category = relative.parts[0] if relative.parts and relative.parts[0] in {"technical", "policies"} else "unknown"
        manifest_entry = self.manifest.get(pdf_path.name, {})
        fingerprint = hashlib.sha256(pdf_path.read_bytes()).hexdigest()

        page_documents: list[Document] = []
        with fitz.open(pdf_path) as pdf:
            for page_number, page in enumerate(pdf, start=1):
                text = _clean_text(page.get_text("text"))
                if not text:
                    continue
                page_documents.append(Document(page_content=text, metadata={"page_number": page_number}))

        if not page_documents:
            raise ValueError("PDF contains no extractable text")

        fallback_title = pdf_path.stem.replace("_", " ")
        title = manifest_entry.get("title") or _title_from_text(page_documents[0].page_content, fallback_title)
        document_id = manifest_entry.get("document_id", f"DOC-{fingerprint[:12]}")
        source_references = tuple(manifest_entry.get("source_references", []))
        fictional = bool(manifest_entry.get("fictional", category == "policies"))
        chunks: list[Document] = []

        for page_document in page_documents:
            page_number = page_document.metadata["page_number"]
            page_chunks = self.splitter.split_documents([page_document])
            for page_chunk_index, chunk in enumerate(page_chunks):
                content_hash = hashlib.sha256(chunk.page_content.encode("utf-8")).hexdigest()[:16]
                chunk_id = f"{document_id}:{fingerprint[:12]}:p{page_number}:c{page_chunk_index}:{content_hash}"
                chunk.metadata = {
                    "document_id": document_id,
                    "document_filename": pdf_path.name,
                    "document_title": title,
                    "category": category,
                    "page_number": page_number,
                    "chunk_id": chunk_id,
                    "source_references": json.dumps(source_references),
                    "fictional": fictional,
                    "document_fingerprint": fingerprint,
                }
                chunks.append(chunk)

        return ProcessedPdf(document_id, pdf_path.name, title, category, fictional, source_references, fingerprint, tuple(chunks))

    def process_all(self) -> tuple[list[ProcessedPdf], list[ProcessingIssue]]:
        documents: list[ProcessedPdf] = []
        issues: list[ProcessingIssue] = []
        for pdf_path in self.discover_pdfs():
            try:
                documents.append(self.process_pdf(pdf_path))
            except (OSError, fitz.FileDataError, ValueError, RuntimeError) as exc:
                issues.append(ProcessingIssue(pdf_path.name, str(exc)))
        return documents, issues

    def iter_processed(self, issues: list[dict[str, str]]):
        """Yield one PDF at a time; callers can pass each document directly to indexing."""
        for pdf_path in self.discover_pdfs():
            try:
                yield self.process_pdf(pdf_path)
            except (OSError, fitz.FileDataError, ValueError, RuntimeError) as exc:
                issues.append({"filename": pdf_path.name, "message": str(exc)})

