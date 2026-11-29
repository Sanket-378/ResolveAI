"""Verify that every generated knowledge-base PDF has extractable text."""

from __future__ import annotations

import json
from pathlib import Path

import fitz


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "knowledge_base" / "source_manifest.json"


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    failures: list[str] = []
    total_pages = 0
    total_chars = 0

    for entry in manifest["documents"]:
        category_dir = "technical" if entry["category"] == "technical" else "policies"
        pdf_path = ROOT / "knowledge_base" / category_dir / entry["filename"]
        if not pdf_path.exists():
            failures.append(f"missing: {pdf_path}")
            continue

        with fitz.open(pdf_path) as pdf:
            page_count = len(pdf)
            text = "\n".join(page.get_text() for page in pdf).strip()
        total_pages += page_count
        total_chars += len(text)

        if page_count < 2 or page_count > 4:
            failures.append(f"page-count {page_count}: {entry['filename']}")
        if not text:
            failures.append(f"empty-text: {entry['filename']}")

        print(f"{entry['filename']}: pages={page_count}, extracted_chars={len(text)}")

    print(f"Checked {len(manifest['documents'])} documents; pages={total_pages}; extracted_chars={total_chars}")
    if failures:
        raise SystemExit("Verification failed:\n- " + "\n- ".join(failures))
    print("Verification passed: every PDF has 2-4 pages and extractable text.")


if __name__ == "__main__":
    main()

