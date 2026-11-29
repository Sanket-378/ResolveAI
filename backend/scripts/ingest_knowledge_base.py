"""Build or refresh the persistent local ChromaDB knowledge base."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.chroma_service import ChromaService
from app.services.document_processing_service import DocumentProcessingService


def main() -> None:
    parser = argparse.ArgumentParser(description="Index ResolveAI knowledge-base PDFs into persistent ChromaDB.")
    parser.add_argument("--quiet", action="store_true", help="Only print the final summary.")
    args = parser.parse_args()

    processor = DocumentProcessingService()
    documents, processing_issues = processor.process_all()
    issues = [{"filename": issue.filename, "message": issue.message} for issue in processing_issues]
    stats = ChromaService().index(documents, issues)

    if not args.quiet:
        for document in documents:
            print(f"indexed {document.filename}: chunks={len(document.chunks)}")
        for issue in issues:
            print(f"skipped {issue['filename']}: {issue['message']}")
    print(
        "knowledge_base_indexed "
        f"documents={stats['document_count']} "
        f"chunks={stats['chunk_count']} "
        f"embedding_dimensions={stats['embedding_dimensions']} "
        f"database={stats['database_path']}"
    )


if __name__ == "__main__":
    main()

