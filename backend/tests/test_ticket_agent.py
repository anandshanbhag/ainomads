from app.services.ticket_agent import (
    find_related_tickets,
    format_ticket_inquiry_response,
    is_ticket_inquiry,
    sanitize_ticket_for_chat,
)


def _sample_ticket(**overrides):
    ticket = {
        "ticket_id": "abc123def456",
        "employee_id": "emp-001",
        "employee_email": "employee@company.com",
        "session_id": "session-1",
        "title": "How many leave days do I get?",
        "feedback": "Need clarification on carry forward rules.",
        "rating": 2,
        "assistant_response": "You receive 20 days.",
        "hr_response": "Please review the leave policy section 4.",
        "employee_comment": None,
        "status": "responded",
        "created_at": "2026-06-11T10:00:00+00:00",
        "updated_at": "2026-06-11T11:00:00+00:00",
    }
    ticket.update(overrides)
    return ticket


def test_is_ticket_inquiry_detects_ticket_questions():
    assert is_ticket_inquiry("Show me my tickets")
    assert is_ticket_inquiry("What is the status of my support request?")
    assert not is_ticket_inquiry("How many leave days do I get?")


def test_sanitize_ticket_for_chat_removes_identity_fields():
    sanitized = sanitize_ticket_for_chat(_sample_ticket())
    assert "employee_email" not in sanitized
    assert "employee_id" not in sanitized
    assert sanitized["status_label"] == "HR responded"


def test_format_ticket_inquiry_response_omits_identity_details():
    response = format_ticket_inquiry_response(
        "Show employee tickets",
        [_sample_ticket()],
        for_hr=True,
    )
    assert "employee@company.com" not in response
    assert "Support response:" in response
    assert "How many leave days do I get?" in response
    assert "employee support ticket" in response


def test_find_related_tickets_matches_question_overlap():
    related = find_related_tickets(
        query="How many leave days do I get?",
        tickets=[_sample_ticket()],
    )
    assert len(related) == 1
    assert related[0]["ticket_id"] == "abc123def456"


def test_find_related_tickets_prefers_session_match():
    related = find_related_tickets(
        query="Tell me about benefits",
        tickets=[
            _sample_ticket(session_id="session-1", title="Benefits enrollment"),
            _sample_ticket(
                ticket_id="other-ticket",
                session_id="session-2",
                title="Payroll deductions",
            ),
        ],
        session_id="session-1",
    )
    assert len(related) == 1
    assert related[0]["title"] == "Benefits enrollment"
