import re
from typing import Any

TICKET_INQUIRY_PATTERNS = (
    r"\bticket(s)?\b",
    r"\bsupport request(s)?\b",
    r"\bemployee (ticket|request)s?\b",
    r"\bcase status\b",
    r"\bticket status\b",
    r"\bstatus of (my|the) (ticket|request)\b",
    r"\b(open|pending|active) (ticket|request)s?\b",
    r"\bawaiting response\b",
    r"\bany update\b",
    r"\braised a (ticket|request)\b",
    r"\bsubmitted a (ticket|request)\b",
)

STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "can",
    "do",
    "for",
    "how",
    "i",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "or",
    "the",
    "to",
    "what",
    "when",
    "where",
    "who",
    "why",
    "with",
    "about",
    "many",
    "much",
    "get",
    "have",
    "does",
    "did",
    "was",
    "were",
    "be",
    "been",
    "being",
    "this",
    "that",
    "these",
    "those",
    "please",
    "tell",
    "show",
    "list",
    "status",
    "ticket",
    "tickets",
    "request",
    "requests",
    "support",
    "open",
    "pending",
    "active",
    "update",
    "responded",
    "response",
}

STATUS_LABELS = {
    "open": "Awaiting HR response",
    "responded": "HR responded",
    "closed": "Closed",
}


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def _query_tokens(query: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", _normalize_text(query))
    return {token for token in tokens if len(token) > 2 and token not in STOP_WORDS}


def is_ticket_inquiry(query: str) -> bool:
    normalized = _normalize_text(query)
    return any(re.search(pattern, normalized) for pattern in TICKET_INQUIRY_PATTERNS)


def sanitize_ticket_for_chat(ticket: dict[str, Any]) -> dict[str, Any]:
    return {
        "ticket_id": ticket.get("ticket_id", ""),
        "title": ticket.get("title", ""),
        "status": ticket.get("status", "open"),
        "status_label": STATUS_LABELS.get(ticket.get("status", "open"), ticket.get("status", "open")),
        "feedback": ticket.get("feedback", ""),
        "hr_response": ticket.get("hr_response"),
        "employee_comment": ticket.get("employee_comment"),
        "created_at": ticket.get("created_at", ""),
        "updated_at": ticket.get("updated_at", ""),
    }


def _ticket_id_from_query(query: str, tickets: list[dict[str, Any]]) -> str | None:
    normalized = _normalize_text(query)
    for ticket in tickets:
        ticket_id = ticket.get("ticket_id", "")
        if ticket_id and ticket_id.lower() in normalized:
            return ticket_id
        short_id = ticket_id[:8]
        if short_id and short_id.lower() in normalized:
            return ticket_id
    return None


def _ticket_relevance_score(query: str, ticket: dict[str, Any]) -> float:
    query_tokens = _query_tokens(query)
    if not query_tokens:
        return 0.0

    title_tokens = _query_tokens(ticket.get("title", ""))
    feedback_tokens = _query_tokens(ticket.get("feedback", ""))
    overlap = len(query_tokens & (title_tokens | feedback_tokens))
    if overlap == 0:
        return 0.0

    normalized_query = _normalize_text(query)
    normalized_title = _normalize_text(ticket.get("title", ""))
    if normalized_title and normalized_title in normalized_query:
        return overlap + 2.0
    if normalized_title and any(token in normalized_title for token in query_tokens):
        return overlap + 1.0
    return float(overlap)


def filter_tickets_for_query(query: str, tickets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not tickets:
        return []

    ticket_id = _ticket_id_from_query(query, tickets)
    if ticket_id:
        return [ticket for ticket in tickets if ticket.get("ticket_id") == ticket_id]

    scored = [
        (ticket, _ticket_relevance_score(query, ticket))
        for ticket in tickets
    ]
    matched = [ticket for ticket, score in scored if score > 0]
    if matched:
        matched.sort(key=lambda ticket: _ticket_relevance_score(query, ticket), reverse=True)
        return matched

    if is_ticket_inquiry(query):
        return tickets

    return []


def find_related_tickets(
    *,
    query: str,
    tickets: list[dict[str, Any]],
    session_id: str | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    if not tickets:
        return []

    active_tickets = [ticket for ticket in tickets if ticket.get("status") != "closed"]
    if not active_tickets:
        return []

    session_matches = [
        ticket
        for ticket in active_tickets
        if session_id and ticket.get("session_id") == session_id
    ]
    if session_matches:
        return [sanitize_ticket_for_chat(ticket) for ticket in session_matches[:limit]]

    scored = [
        (ticket, _ticket_relevance_score(query, ticket))
        for ticket in active_tickets
    ]
    related = [ticket for ticket, score in scored if score >= 2.0]
    related.sort(key=lambda ticket: _ticket_relevance_score(query, ticket), reverse=True)
    return [sanitize_ticket_for_chat(ticket) for ticket in related[:limit]]


def _format_ticket_block(ticket: dict[str, Any], *, for_hr: bool = False) -> str:
    sanitized = sanitize_ticket_for_chat(ticket)
    lines = [
        f"**Ticket {sanitized['ticket_id'][:8]}**",
        f"- Question: {sanitized['title']}",
        f"- Status: {sanitized['status_label']}",
    ]
    if sanitized.get("feedback"):
        lines.append(f"- Details: {sanitized['feedback']}")
    if sanitized.get("hr_response"):
        lines.append(f"- Support response: {sanitized['hr_response']}")
    if sanitized.get("employee_comment"):
        follow_up_label = "Employee follow-up" if for_hr else "Your follow-up"
        lines.append(f"- {follow_up_label}: {sanitized['employee_comment']}")
    lines.append(f"- Last updated: {sanitized['updated_at'] or sanitized['created_at']}")
    return "\n".join(lines)


def format_ticket_inquiry_response(
    query: str,
    tickets: list[dict[str, Any]],
    *,
    for_hr: bool = False,
) -> str:
    matched = filter_tickets_for_query(query, tickets)
    if not matched:
        if tickets:
            intro = (
                "I could not find a support ticket that matches that request. "
                "Here are the current employee tickets:\n\n"
                if for_hr
                else "I could not find a support ticket that matches that request. "
                "Here are your current tickets:\n\n"
            )
            return intro + "\n\n".join(
                _format_ticket_block(ticket, for_hr=for_hr) for ticket in tickets
            )
        if for_hr:
            return "There are no employee support tickets yet."
        return (
            "You do not have any support tickets yet. "
            "If you need help from HR, ask a question in chat and use "
            "\"Create ticket\" when the answer is not helpful."
        )

    if len(matched) == 1:
        intro = (
            "Here is the matching employee support ticket:\n\n"
            if for_hr
            else "Here is the matching support ticket:\n\n"
        )
        return intro + _format_ticket_block(matched[0], for_hr=for_hr)

    return (
        f"I found {len(matched)} matching employee support tickets:\n\n"
        if for_hr
        else f"I found {len(matched)} matching support tickets:\n\n"
    ) + "\n\n".join(_format_ticket_block(ticket, for_hr=for_hr) for ticket in matched)


def format_related_tickets_section(
    tickets: list[dict[str, Any]],
    *,
    for_hr: bool = False,
) -> str:
    if not tickets:
        return ""

    blocks = "\n\n".join(_format_ticket_block(ticket, for_hr=for_hr) for ticket in tickets)
    if for_hr:
        return (
            "\n\n---\n\n**Related employee support tickets**\n\n"
            "These open tickets may be relevant to this question:\n\n"
            f"{blocks}"
        )
    return (
        "\n\n---\n\n**Related support tickets**\n\n"
        "You already have open tickets that may be relevant to this question:\n\n"
        f"{blocks}"
    )
