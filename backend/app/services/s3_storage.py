import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import settings
from app.services.aws_clients import aws_client_kwargs

_s3_client = None


class S3StorageError(Exception):
    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


def get_s3_client():
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client("s3", **aws_client_kwargs())
    return _s3_client


def upload_policy_document(*, file_bytes: bytes, s3_key: str, content_type: str) -> str:
    bucket = settings.s3_policy_bucket.strip()
    if not bucket:
        raise S3StorageError("S3 policy bucket is not configured")

    client = get_s3_client()
    try:
        client.put_object(
            Bucket=bucket,
            Key=s3_key,
            Body=file_bytes,
            ContentType=content_type,
        )
    except ClientError as exc:
        error = exc.response.get("Error", {})
        code = error.get("Code", "S3Error")
        message = error.get("Message", str(exc))
        raise S3StorageError(message, code=code) from exc
    except BotoCoreError as exc:
        raise S3StorageError(str(exc)) from exc

    return f"s3://{bucket}/{s3_key}"


PRESIGNED_DOWNLOAD_EXPIRY_SECONDS = 300


def _validate_policy_s3_key(s3_key: str) -> str:
    key = s3_key.strip().lstrip("/")
    if not key.startswith("policies/"):
        raise S3StorageError("Invalid document key")
    if ".." in key.split("/"):
        raise S3StorageError("Invalid document key")
    return key


def list_policy_documents(*, prefix: str = "policies/") -> list[dict]:
    bucket = settings.s3_policy_bucket.strip()
    if not bucket:
        raise S3StorageError("S3 policy bucket is not configured")

    client = get_s3_client()
    documents: list[dict] = []
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                key = obj.get("Key", "")
                if not key or key.endswith("/"):
                    continue

                parts = key.split("/")
                if len(parts) < 4:
                    continue

                policy_id = parts[1]
                version_part = parts[2]
                filename = parts[-1]
                version = None
                if version_part.startswith("v") and version_part[1:].isdigit():
                    version = int(version_part[1:])

                last_modified = obj.get("LastModified")
                documents.append(
                    {
                        "s3_key": key,
                        "filename": filename,
                        "policy_id": policy_id,
                        "version": version,
                        "size_bytes": obj.get("Size", 0),
                        "uploaded_at": last_modified.isoformat() if last_modified else None,
                    }
                )
    except ClientError as exc:
        error = exc.response.get("Error", {})
        code = error.get("Code", "S3Error")
        message = error.get("Message", str(exc))
        raise S3StorageError(message, code=code) from exc
    except BotoCoreError as exc:
        raise S3StorageError(str(exc)) from exc

    documents.sort(key=lambda item: item.get("uploaded_at") or "", reverse=True)
    return documents


def generate_presigned_download_url(*, s3_key: str, expires_in: int = PRESIGNED_DOWNLOAD_EXPIRY_SECONDS) -> str:
    bucket = settings.s3_policy_bucket.strip()
    if not bucket:
        raise S3StorageError("S3 policy bucket is not configured")

    key = _validate_policy_s3_key(s3_key)
    client = get_s3_client()
    try:
        return client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expires_in,
        )
    except ClientError as exc:
        error = exc.response.get("Error", {})
        code = error.get("Code", "S3Error")
        message = error.get("Message", str(exc))
        raise S3StorageError(message, code=code) from exc
    except BotoCoreError as exc:
        raise S3StorageError(str(exc)) from exc
