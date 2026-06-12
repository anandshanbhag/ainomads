from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import require_admin
from app.api.routes.auth import UserResponse, get_current_user
from app.services.ticket_store import (
    TicketNotFoundError,
    TicketPermissionError,
    TicketStatusError,
    add_employee_comment,
    close_ticket,
    create_ticket,
    get_ticket,
    list_active_tickets_for_user,
    list_all_tickets,
    respond_to_ticket,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])


class CreateTicketRequest(BaseModel):
    employee_id: str = Field(default="emp-001")
    session_id: str | None = None
    title: str = Field(min_length=1, max_length=500)
    feedback: str = Field(min_length=1, max_length=5000)
    rating: int = Field(ge=1, le=5)
    assistant_response: str | None = None


class RespondTicketRequest(BaseModel):
    hr_response: str = Field(min_length=1, max_length=5000)


class EmployeeCommentRequest(BaseModel):
    comment: str = Field(min_length=1, max_length=5000)


class TicketResponse(BaseModel):
    ticket_id: str
    employee_id: str
    employee_email: str
    session_id: str | None
    title: str
    feedback: str
    rating: int
    assistant_response: str | None
    hr_response: str | None = None
    employee_comment: str | None = None
    status: str
    created_at: str
    updated_at: str = ""


class TicketListResponse(BaseModel):
    tickets: list[TicketResponse]


def _ticket_error(exc: Exception) -> HTTPException:
    if isinstance(exc, TicketNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    if isinstance(exc, TicketPermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, TicketStatusError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    raise exc


@router.get("", response_model=TicketListResponse)
def list_tickets(_: UserResponse = Depends(require_admin)):
    tickets = list_all_tickets()
    return TicketListResponse(tickets=[TicketResponse(**ticket) for ticket in tickets])


@router.get("/mine", response_model=TicketListResponse)
def list_my_tickets(current_user: UserResponse = Depends(get_current_user)):
    tickets = list_active_tickets_for_user(employee_email=current_user.email)
    return TicketListResponse(tickets=[TicketResponse(**ticket) for ticket in tickets])


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket_detail(ticket_id: str, current_user: UserResponse = Depends(get_current_user)):
    try:
        ticket = get_ticket(ticket_id=ticket_id)
    except TicketNotFoundError as exc:
        raise _ticket_error(exc) from exc

    if current_user.role != "admin" and ticket["employee_email"] != current_user.email:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return TicketResponse(**ticket)


@router.post("", response_model=TicketResponse)
def submit_ticket(
    request: CreateTicketRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    ticket = create_ticket(
        employee_id=request.employee_id,
        employee_email=current_user.email,
        title=request.title.strip(),
        feedback=request.feedback.strip(),
        rating=request.rating,
        session_id=request.session_id,
        assistant_response=request.assistant_response,
    )
    return TicketResponse(**ticket)


@router.patch("/{ticket_id}/respond", response_model=TicketResponse)
def hr_respond_to_ticket(
    ticket_id: str,
    request: RespondTicketRequest,
    _: UserResponse = Depends(require_admin),
):
    try:
        ticket = respond_to_ticket(ticket_id=ticket_id, hr_response=request.hr_response)
    except (TicketNotFoundError, TicketStatusError) as exc:
        raise _ticket_error(exc) from exc
    return TicketResponse(**ticket)


@router.patch("/{ticket_id}/close", response_model=TicketResponse)
def employee_close_ticket(
    ticket_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    try:
        ticket = close_ticket(ticket_id=ticket_id, employee_email=current_user.email)
    except (TicketNotFoundError, TicketPermissionError, TicketStatusError) as exc:
        raise _ticket_error(exc) from exc
    return TicketResponse(**ticket)


@router.patch("/{ticket_id}/comment", response_model=TicketResponse)
def employee_comment_on_ticket(
    ticket_id: str,
    request: EmployeeCommentRequest,
    current_user: UserResponse = Depends(get_current_user),
):
    try:
        ticket = add_employee_comment(
            ticket_id=ticket_id,
            employee_email=current_user.email,
            comment=request.comment,
        )
    except (TicketNotFoundError, TicketPermissionError, TicketStatusError) as exc:
        raise _ticket_error(exc) from exc
    return TicketResponse(**ticket)
