from io import BytesIO
from pathlib import Path

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

DOCX_EXTENSION = ".docx"
TEXTRACT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}


class DocumentExtractionError(Exception):
    pass


def file_extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def resolve_content_type(filename: str, uploaded_type: str | None) -> str:
    if uploaded_type and uploaded_type != "application/octet-stream":
        return uploaded_type
    return CONTENT_TYPES.get(file_extension(filename), "application/octet-stream")


def extract_text_from_docx_bytes(file_bytes: bytes) -> str:
    if not file_bytes:
        raise DocumentExtractionError("Empty document")

    try:
        document = Document(BytesIO(file_bytes))
    except PackageNotFoundError as exc:
        raise DocumentExtractionError("File is not a valid DOCX document") from exc
    except Exception as exc:
        raise DocumentExtractionError(f"Could not read DOCX file: {exc}") from exc

    parts: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)

    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    text = "\n".join(parts).strip()
    if not text:
        raise DocumentExtractionError("DOCX file contains no extractable text")

    return text


def validate_docx_upload(file_bytes: bytes) -> None:
    extract_text_from_docx_bytes(file_bytes)
