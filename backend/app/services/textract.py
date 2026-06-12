import boto3

from app.services.aws_clients import aws_client_kwargs
from app.services.document_extraction import (
    DOCX_EXTENSION,
    DocumentExtractionError,
    extract_text_from_docx_bytes,
    file_extension,
)
from app.services.s3_storage import get_s3_client

_textract_client = None


def get_textract_client():
    global _textract_client
    if _textract_client is None:
        _textract_client = boto3.client("textract", **aws_client_kwargs())
    return _textract_client


def extract_text_with_textract(*, bucket: str, key: str) -> str:
    client = get_textract_client()
    response = client.detect_document_text(
        Document={"S3Object": {"Bucket": bucket, "Name": key}}
    )

    lines: list[str] = []
    for block in response.get("Blocks", []):
        if block.get("BlockType") == "LINE" and block.get("Text"):
            lines.append(block["Text"])

    text = "\n".join(lines).strip()
    if not text:
        raise DocumentExtractionError("No text could be extracted from the document")

    return text


def extract_text_from_s3(*, bucket: str, key: str) -> str:
    extension = file_extension(key)
    if extension == DOCX_EXTENSION:
        response = get_s3_client().get_object(Bucket=bucket, Key=key)
        return extract_text_from_docx_bytes(response["Body"].read())

    return extract_text_with_textract(bucket=bucket, key=key)
