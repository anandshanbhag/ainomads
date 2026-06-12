import re
import unicodedata
import uuid
from datetime import UTC, datetime
from pathlib import Path


def slugify_filename(filename: str) -> str:
    stem = Path(filename).stem.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    return slug or f"policy-{uuid.uuid4().hex[:8]}"


def clean_text(raw_text: str) -> str:
    text = unicodedata.normalize("NFKC", raw_text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(?m)^\s*Page\s+\d+\s*$", "", text, flags=re.IGNORECASE)
    return text.strip()


def chunk_text(text: str, max_chars: int = 1000, overlap: int = 150) -> list[str]:
    if not text:
        return []

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= max_chars:
            current = candidate
            continue

        if current:
            chunks.append(current)
            tail = current[-overlap:] if overlap else ""
            current = f"{tail}\n\n{paragraph}".strip() if tail else paragraph
        else:
            for index in range(0, len(paragraph), max_chars - overlap):
                chunks.append(paragraph[index : index + max_chars])
            current = ""

        while len(current) > max_chars:
            chunks.append(current[:max_chars])
            current = current[max_chars - overlap :].strip()

    if current:
        chunks.append(current)

    return chunks


def enrich_chunks(
    chunks: list[str],
    *,
    policy_id: str,
    version: int,
    filename: str,
    s3_key: str,
    uploaded_by: str,
) -> list[dict]:
    now = datetime.now(UTC)
    documents: list[dict] = []

    for index, chunk in enumerate(chunks):
        section_title = chunk.split("\n", 1)[0][:120] if chunk else ""
        documents.append(
            {
                "chunk_id": f"{policy_id}-v{version}-{index:04d}",
                "policy_id": policy_id,
                "version": version,
                "text": chunk,
                "category": "policy",
                "region": "GLOBAL",
                "doc_type": Path(filename).suffix.lstrip(".").lower() or "document",
                "section_title": section_title,
                "source_filename": filename,
                "s3_key": s3_key,
                "uploaded_by": uploaded_by,
                "status": "active",
                "chunk_index": index,
                "indexed_at": now,
            }
        )

    return documents
