from io import BytesIO
from unittest.mock import patch

import pytest
from docx import Document


def _make_docx_bytes(text: str) -> bytes:
    document = Document()
    document.add_paragraph(text)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _admin_token(client) -> str:
    response = client.post(
        "/api/auth/login",
        json={"email": "hr@company.com", "password": "hrpass"},
    )
    return response.json()["access_token"]


def _employee_token(client) -> str:
    response = client.post(
        "/api/auth/login",
        json={"email": "employee@company.com", "password": "emppass"},
    )
    return response.json()["access_token"]


def test_upload_requires_admin(client):
    token = _employee_token(client)
    response = client.post(
        "/api/policies/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("policy.pdf", b"%PDF-1.4 sample", "application/pdf")},
    )
    assert response.status_code == 403


@patch(
    "app.api.routes.policies.list_policy_documents",
    return_value=[
        {
            "s3_key": "policies/leave-policy/v1/leave-policy.pdf",
            "filename": "leave-policy.pdf",
            "policy_id": "leave-policy",
            "version": 1,
            "size_bytes": 1024,
            "uploaded_at": "2025-01-01T00:00:00+00:00",
        }
    ],
)
def test_list_documents_admin_success(mock_list, client):
    token = _admin_token(client)
    response = client.get(
        "/api/policies/documents",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["documents"]) == 1
    assert body["documents"][0]["filename"] == "leave-policy.pdf"
    mock_list.assert_called_once()


def test_list_documents_requires_admin(client):
    token = _employee_token(client)
    response = client.get(
        "/api/policies/documents",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


@patch("app.api.routes.policies.generate_presigned_download_url", return_value="https://example.com/presigned")
def test_policy_download_url_admin_success(mock_presign, client):
    token = _admin_token(client)
    response = client.post(
        "/api/policies/download-url",
        headers={"Authorization": f"Bearer {token}"},
        json={"s3_key": "policies/leave-policy/v1/leave-policy.pdf"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["url"] == "https://example.com/presigned"
    assert body["filename"] == "leave-policy.pdf"
    mock_presign.assert_called_once()


@patch("app.api.routes.policies._run_ingestion_job")
@patch("app.api.routes.policies.upload_policy_document", return_value="s3://ai-nomads/key")
def test_upload_admin_success(mock_upload, mock_ingest, client):
    token = _admin_token(client)
    response = client.post(
        "/api/policies/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("leave-policy.pdf", b"%PDF-1.4 sample content", "application/pdf")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["policy_id"] == "leave-policy"
    assert body["s3_bucket"] == "ai-nomads"
    assert body["status"] == "pending"
    mock_upload.assert_called_once()


@patch("app.api.routes.policies._run_ingestion_job")
@patch("app.api.routes.policies.upload_policy_document", return_value="s3://ai-nomads/key")
def test_upload_docx_admin_success(mock_upload, mock_ingest, client):
    token = _admin_token(client)
    docx_bytes = _make_docx_bytes("Leave Policy\n\nEmployees receive paid leave.")
    response = client.post(
        "/api/policies/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "leave-policy.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["policy_id"] == "leave-policy"
    assert body["filename"] == "leave-policy.docx"
    mock_upload.assert_called_once()


def test_upload_rejects_invalid_docx(client):
    token = _admin_token(client)
    response = client.post(
        "/api/policies/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("broken.docx", b"not-a-docx", "application/octet-stream")},
    )
    assert response.status_code == 400
    assert "DOCX" in response.json()["detail"]


def test_docx_text_extraction():
    from app.services.document_extraction import extract_text_from_docx_bytes

    docx_bytes = _make_docx_bytes("Remote Work Policy\n\nEmployees may work remotely.")
    text = extract_text_from_docx_bytes(docx_bytes)
    assert "Remote Work Policy" in text
    assert "Employees may work remotely." in text


@patch("app.agents.ingestion.nodes.store_policy_chunks", return_value=1)
@patch("app.agents.ingestion.nodes.embed_texts", side_effect=lambda texts: [[0.1, 0.2] for _ in texts])
@patch("app.agents.ingestion.nodes.extract_text_from_s3")
def test_ingestion_graph_pipeline_docx(mock_extract, mock_embed, mock_store):
    from app.agents.ingestion.graph import run_ingestion_pipeline
    from app.services.document_extraction import extract_text_from_docx_bytes

    docx_bytes = _make_docx_bytes("Leave Policy\n\nEmployees receive paid leave.")
    mock_extract.return_value = extract_text_from_docx_bytes(docx_bytes)

    result = run_ingestion_pipeline(
        job_id="job-docx",
        s3_bucket="ai-nomads",
        s3_key="policies/leave/v1/leave.docx",
        policy_id="leave",
        filename="leave.docx",
        uploaded_by="hr@company.com",
    )

    assert result["chunk_count"] == 1
    assert result["chunk_documents"][0]["doc_type"] == "docx"


def test_text_cleaning_and_chunking():
    from app.services.text_processing import chunk_text, clean_text, enrich_chunks, slugify_filename

    raw = "Page 1\n\nLeave   Policy\n\nEmployees receive 20 days."
    cleaned = clean_text(raw)
    assert "Page 1" not in cleaned
    assert "Leave Policy" in cleaned

    chunks = chunk_text(cleaned, max_chars=30, overlap=5)
    assert len(chunks) >= 1

    docs = enrich_chunks(
        chunks,
        policy_id="leave-policy",
        version=1,
        filename="leave-policy.pdf",
        s3_key="policies/leave-policy/v1/leave-policy.pdf",
        uploaded_by="hr@company.com",
    )
    assert docs[0]["chunk_id"] == "leave-policy-v1-0000"
    assert docs[0]["uploaded_by"] == "hr@company.com"
    assert slugify_filename("Leave Policy 2025.PDF") == "leave-policy-2025"


@patch("app.agents.ingestion.nodes.store_policy_chunks", return_value=1)
@patch("app.agents.ingestion.nodes.embed_texts", side_effect=lambda texts: [[0.1, 0.2] for _ in texts])
@patch(
    "app.agents.ingestion.nodes.extract_text_from_s3",
    return_value="Leave Policy\n\nEmployees receive paid leave.",
)
def test_ingestion_graph_pipeline(mock_extract, mock_embed, mock_store):
    from app.agents.ingestion.graph import run_ingestion_pipeline

    result = run_ingestion_pipeline(
        job_id="job-1",
        s3_bucket="ai-nomads",
        s3_key="policies/leave/v1/leave.pdf",
        policy_id="leave",
        filename="leave.pdf",
        uploaded_by="hr@company.com",
    )

    assert result["pipeline_steps"] == [
        "textract",
        "clean_chunk",
        "metadata",
        "embed",
        "store_mongodb",
    ]
    assert result["chunk_count"] == 1
    assert len(result["chunk_documents"]) == 1
    assert "embedding" in result["chunk_documents"][0]
