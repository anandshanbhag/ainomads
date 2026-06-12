from typing import TypedDict


class IngestionState(TypedDict, total=False):
    job_id: str
    s3_bucket: str
    s3_key: str
    policy_id: str
    version: int
    filename: str
    uploaded_by: str
    raw_text: str
    cleaned_text: str
    chunks: list[str]
    chunk_documents: list[dict]
    pipeline_steps: list[str]
    chunk_count: int
    error: str | None
