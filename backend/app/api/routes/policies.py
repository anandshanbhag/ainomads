import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.agents.ingestion.graph import run_ingestion_pipeline
from app.api.deps import require_admin
from app.api.routes.auth import UserResponse
from app.config import settings
from app.services.document_extraction import (
    DOCX_EXTENSION,
    DocumentExtractionError,
    resolve_content_type,
    validate_docx_upload,
)
from app.services.ingestion_jobs import JobStatus, create_job, get_job, update_job
from app.services.s3_storage import (
    PRESIGNED_DOWNLOAD_EXPIRY_SECONDS,
    S3StorageError,
    generate_presigned_download_url,
    list_policy_documents,
    upload_policy_document,
)
from app.services.text_processing import slugify_filename

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/policies", tags=["policies"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024


class DownloadUrlRequest(BaseModel):
    s3_key: str = Field(min_length=1)


class DownloadUrlResponse(BaseModel):
    url: str
    expires_in: int
    filename: str


def _validate_upload(file: UploadFile, file_bytes: bytes) -> None:
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File exceeds 10 MB limit",
        )
    if not file_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")

    if extension == DOCX_EXTENSION:
        try:
            validate_docx_upload(file_bytes)
        except DocumentExtractionError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc


def _run_ingestion_job(job_id: str) -> None:
    job = get_job(job_id)
    if job is None:
        return

    update_job(job_id, status=JobStatus.PROCESSING)
    try:
        result = run_ingestion_pipeline(
            job_id=job_id,
            s3_bucket=settings.s3_policy_bucket,
            s3_key=job.s3_key,
            policy_id=job.policy_id,
            filename=job.filename,
            uploaded_by=job.uploaded_by,
        )
        update_job(
            job_id,
            status=JobStatus.COMPLETED,
            pipeline_steps=result.get("pipeline_steps", []),
            chunk_count=result.get("chunk_count", 0),
        )
    except Exception as exc:
        logger.exception("Ingestion failed for job %s", job_id)
        update_job(job_id, status=JobStatus.FAILED, error=str(exc))


@router.get("/documents")
def list_uploaded_documents(_: UserResponse = Depends(require_admin)):
    try:
        documents = list_policy_documents()
    except S3StorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    return {"documents": documents}


@router.post("/download-url", response_model=DownloadUrlResponse)
def get_document_download_url(
    request: DownloadUrlRequest,
    _: UserResponse = Depends(require_admin),
):
    try:
        url = generate_presigned_download_url(s3_key=request.s3_key)
    except S3StorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    filename = Path(request.s3_key.strip().lstrip("/")).name or "document"
    return DownloadUrlResponse(
        url=url,
        expires_in=PRESIGNED_DOWNLOAD_EXPIRY_SECONDS,
        filename=filename,
    )


@router.post("/upload")
async def upload_policy(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: UserResponse = Depends(require_admin),
):
    file_bytes = await file.read()
    _validate_upload(file, file_bytes)

    filename = Path(file.filename or "document.pdf").name
    policy_id = slugify_filename(filename)
    version = 1
    job_id = uuid.uuid4().hex
    s3_key = f"policies/{policy_id}/v{version}/{filename}"

    try:
        upload_policy_document(
            file_bytes=file_bytes,
            s3_key=s3_key,
            content_type=resolve_content_type(filename, file.content_type),
        )
    except S3StorageError as exc:
        logger.exception("S3 upload failed for %s", filename)
        detail = f"Failed to store document in S3"
        if exc.code:
            detail = f"{detail} ({exc.code})"
        if exc.code in {"ExpiredToken", "InvalidToken", "TokenRefreshRequired"}:
            detail = "AWS credentials have expired. Refresh your access keys and try again."
        elif exc.code in {"InvalidAccessKeyId", "SignatureDoesNotMatch", "InvalidClientTokenId"}:
            detail = (
                "AWS credentials are invalid. Leave AWS_ACCESS_KEY_ID empty to use SSO, "
                "or set AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, and AWS_SESSION_TOKEN together."
            )
        elif str(exc):
            detail = f"{detail}: {exc}"
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=detail,
        ) from exc

    job = create_job(
        job_id=job_id,
        policy_id=policy_id,
        filename=filename,
        s3_key=s3_key,
        uploaded_by=current_user.email,
    )
    background_tasks.add_task(_run_ingestion_job, job_id)

    return {
        "job_id": job.job_id,
        "policy_id": job.policy_id,
        "filename": job.filename,
        "s3_bucket": settings.s3_policy_bucket,
        "s3_key": job.s3_key,
        "status": job.status.value,
        "message": "Document uploaded to S3. RAG ingestion started.",
    }


@router.get("/jobs/{job_id}")
def get_ingestion_job(job_id: str, _: UserResponse = Depends(require_admin)):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job.to_dict()
