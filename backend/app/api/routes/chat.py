import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from langchain_core.messages import HumanMessage
from langsmith import traceable
from pydantic import BaseModel, Field

from app.agents.graph import hr_support_graph
from app.api.deps import get_optional_user
from app.api.routes.auth import UserResponse
from app.services.employee import get_employee
from app.services.s3_storage import (
    PRESIGNED_DOWNLOAD_EXPIRY_SECONDS,
    S3StorageError,
    generate_presigned_download_url,
)

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    employee_id: str = Field(default="emp-001")
    session_id: str | None = None


class RelatedTicketResponse(BaseModel):
    ticket_id: str
    title: str
    status: str
    status_label: str
    feedback: str = ""
    hr_response: str | None = None
    employee_comment: str | None = None
    created_at: str = ""
    updated_at: str = ""


class ChatResponse(BaseModel):
    session_id: str
    employee_id: str
    response: str
    agent_path: list[str]
    citations: list[dict] = Field(default_factory=list)
    related_tickets: list[RelatedTicketResponse] = Field(default_factory=list)


class DownloadUrlRequest(BaseModel):
    s3_key: str = Field(min_length=1)


class DownloadUrlResponse(BaseModel):
    url: str
    expires_in: int
    filename: str


@traceable(name="hr_support_chat", run_type="chain")
def run_graph(
    session_id: str,
    employee_id: str,
    message: str,
    *,
    is_hr_admin: bool = False,
) -> dict:
    result = hr_support_graph.invoke(
        {
            "session_id": session_id,
            "employee_id": employee_id,
            "is_hr_admin": is_hr_admin,
            "messages": [HumanMessage(content=message)],
            "agent_path": [],
            "route": "policy",
            "user_query": "",
            "retrieved_chunks": [],
            "citations": [],
            "draft_response": "",
            "related_tickets": [],
        }
    )
    return {
        "draft_response": result.get("draft_response", ""),
        "agent_path": result.get("agent_path", []),
        "citations": result.get("citations", []),
        "related_tickets": result.get("related_tickets", []),
    }


@router.post("", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    current_user: UserResponse | None = Depends(get_optional_user),
):
    if get_employee(request.employee_id) is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    is_hr_admin = bool(current_user and current_user.role == "admin")

    session_id = request.session_id or str(uuid.uuid4())
    result = run_graph(
        session_id,
        request.employee_id,
        request.message,
        is_hr_admin=is_hr_admin,
    )

    return ChatResponse(
        session_id=session_id,
        employee_id=request.employee_id,
        response=result.get("draft_response") or "No response generated.",
        agent_path=result.get("agent_path", []),
        citations=result.get("citations", []),
        related_tickets=result.get("related_tickets", []),
    )


@router.post("/download-url", response_model=DownloadUrlResponse)
def get_citation_download_url(request: DownloadUrlRequest):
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
