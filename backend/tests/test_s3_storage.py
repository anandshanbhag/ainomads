import pytest
from datetime import datetime, timezone

from app.services.s3_storage import (
    PRESIGNED_DOWNLOAD_EXPIRY_SECONDS,
    S3StorageError,
    _validate_policy_s3_key,
    generate_presigned_download_url,
    list_policy_documents,
)


def test_validate_policy_s3_key():
    assert _validate_policy_s3_key("policies/leave/v1/leave.pdf") == "policies/leave/v1/leave.pdf"


def test_validate_policy_s3_key_rejects_invalid():
    with pytest.raises(S3StorageError):
        _validate_policy_s3_key("other/secret.pdf")


@pytest.mark.parametrize("key", ["policies/../secret.pdf", "policies/leave/../secret.pdf"])
def test_validate_policy_s3_key_rejects_traversal(key):
    with pytest.raises(S3StorageError):
        _validate_policy_s3_key(key)


def test_generate_presigned_download_url(monkeypatch):
    captured = {}

    class FakeClient:
        def generate_presigned_url(self, ClientMethod, Params, ExpiresIn):
            captured["ClientMethod"] = ClientMethod
            captured["Params"] = Params
            captured["ExpiresIn"] = ExpiresIn
            return "https://example.com/presigned"

    monkeypatch.setattr("app.services.s3_storage.get_s3_client", lambda: FakeClient())
    monkeypatch.setattr("app.services.s3_storage.settings.s3_policy_bucket", "ai-nomads")

    url = generate_presigned_download_url(s3_key="policies/leave/v1/leave.pdf")
    assert url == "https://example.com/presigned"
    assert captured["ClientMethod"] == "get_object"
    assert captured["Params"] == {"Bucket": "ai-nomads", "Key": "policies/leave/v1/leave.pdf"}
    assert captured["ExpiresIn"] == PRESIGNED_DOWNLOAD_EXPIRY_SECONDS


def test_list_policy_documents(monkeypatch):
    class FakePaginator:
        def paginate(self, Bucket, Prefix):
            assert Bucket == "ai-nomads"
            assert Prefix == "policies/"
            return [
                {
                    "Contents": [
                        {
                            "Key": "policies/leave-policy/v1/leave-policy.pdf",
                            "Size": 2048,
                            "LastModified": datetime(2025, 1, 2, tzinfo=timezone.utc),
                        }
                    ]
                }
            ]

    class FakeClient:
        def get_paginator(self, name):
            assert name == "list_objects_v2"
            return FakePaginator()

    monkeypatch.setattr("app.services.s3_storage.get_s3_client", lambda: FakeClient())
    monkeypatch.setattr("app.services.s3_storage.settings.s3_policy_bucket", "ai-nomads")

    documents = list_policy_documents()
    assert len(documents) == 1
    assert documents[0]["filename"] == "leave-policy.pdf"
    assert documents[0]["policy_id"] == "leave-policy"
    assert documents[0]["version"] == 1
    assert documents[0]["size_bytes"] == 2048
