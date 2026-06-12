import uuid
from datetime import UTC, datetime
from typing import Any

from app.config import settings
from app.services.mongodb_store import get_mongo_client


class TicketNotFoundError(Exception):
    pass


class TicketPermissionError(Exception):
    pass


class TicketStatusError(Exception):
    pass


def get_tickets_collection():
    client = get_mongo_client()
    return client[settings.mongodb_db_name][settings.mongodb_tickets_collection]


def _serialize_datetime(value) -> str:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value) if value else ""


def _serialize_ticket(document: dict) -> dict[str, Any]:
    return {
        "ticket_id": document.get("ticket_id", ""),
        "employee_id": document.get("employee_id", ""),
        "employee_email": document.get("employee_email", ""),
        "session_id": document.get("session_id"),
        "title": document.get("title", ""),
        "feedback": document.get("feedback", ""),
        "rating": document.get("rating", 0),
        "assistant_response": document.get("assistant_response"),
        "hr_response": document.get("hr_response"),
        "employee_comment": document.get("employee_comment"),
        "status": document.get("status", "open"),
        "created_at": _serialize_datetime(document.get("created_at")),
        "updated_at": _serialize_datetime(document.get("updated_at")),
    }


def _get_ticket_document(ticket_id: str) -> dict:
    document = get_tickets_collection().find_one({"ticket_id": ticket_id})
    if document is None:
        raise TicketNotFoundError(ticket_id)
    return document


def create_ticket(
    *,
    employee_id: str,
    employee_email: str,
    title: str,
    feedback: str,
    rating: int,
    session_id: str | None = None,
    assistant_response: str | None = None,
) -> dict[str, Any]:
    now = datetime.now(UTC)
    ticket_id = uuid.uuid4().hex
    record = {
        "ticket_id": ticket_id,
        "employee_id": employee_id,
        "employee_email": employee_email,
        "session_id": session_id,
        "title": title,
        "feedback": feedback,
        "rating": rating,
        "assistant_response": assistant_response,
        "hr_response": None,
        "employee_comment": None,
        "status": "open",
        "created_at": now,
        "updated_at": now,
    }
    get_tickets_collection().insert_one(record)
    return _serialize_ticket(record)


def list_all_tickets() -> list[dict[str, Any]]:
    cursor = get_tickets_collection().find().sort("created_at", -1)
    return [_serialize_ticket(document) for document in cursor]


def list_active_tickets_for_user(*, employee_email: str) -> list[dict[str, Any]]:
    cursor = (
        get_tickets_collection()
        .find({"employee_email": employee_email, "status": {"$ne": "closed"}})
        .sort("created_at", -1)
    )
    return [_serialize_ticket(document) for document in cursor]


def list_tickets_for_user(*, employee_email: str) -> list[dict[str, Any]]:
    cursor = (
        get_tickets_collection()
        .find({"employee_email": employee_email})
        .sort("created_at", -1)
    )
    return [_serialize_ticket(document) for document in cursor]


def get_ticket(*, ticket_id: str) -> dict[str, Any]:
    return _serialize_ticket(_get_ticket_document(ticket_id))


def _assert_employee_owner(document: dict, employee_email: str) -> None:
    if document.get("employee_email") != employee_email:
        raise TicketPermissionError("You do not have access to this ticket")


def respond_to_ticket(*, ticket_id: str, hr_response: str) -> dict[str, Any]:
    document = _get_ticket_document(ticket_id)
    if document.get("status") == "closed":
        raise TicketStatusError("Closed tickets cannot be updated")

    now = datetime.now(UTC)
    get_tickets_collection().update_one(
        {"ticket_id": ticket_id},
        {
            "$set": {
                "hr_response": hr_response.strip(),
                "status": "responded",
                "updated_at": now,
            }
        },
    )
    return get_ticket(ticket_id=ticket_id)


def close_ticket(*, ticket_id: str, employee_email: str) -> dict[str, Any]:
    document = _get_ticket_document(ticket_id)
    _assert_employee_owner(document, employee_email)
    if document.get("status") != "responded":
        raise TicketStatusError("Only responded tickets can be closed")

    now = datetime.now(UTC)
    get_tickets_collection().update_one(
        {"ticket_id": ticket_id},
        {"$set": {"status": "closed", "updated_at": now}},
    )
    return get_ticket(ticket_id=ticket_id)


def add_employee_comment(
    *,
    ticket_id: str,
    employee_email: str,
    comment: str,
) -> dict[str, Any]:
    document = _get_ticket_document(ticket_id)
    _assert_employee_owner(document, employee_email)
    if document.get("status") != "responded":
        raise TicketStatusError("You can only comment after HR has responded")

    now = datetime.now(UTC)
    get_tickets_collection().update_one(
        {"ticket_id": ticket_id},
        {
            "$set": {
                "employee_comment": comment.strip(),
                "status": "open",
                "updated_at": now,
            }
        },
    )
    return get_ticket(ticket_id=ticket_id)
