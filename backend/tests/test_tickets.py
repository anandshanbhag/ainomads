from unittest.mock import MagicMock, patch


@patch("app.services.ticket_store.get_tickets_collection")
def test_create_ticket(mock_get_collection):
    from app.services.ticket_store import create_ticket

    mock_collection = MagicMock()
    mock_get_collection.return_value = mock_collection

    ticket = create_ticket(
        employee_id="emp-001",
        employee_email="employee@company.com",
        title="How many leave days do I get?",
        feedback="The answer was incomplete.",
        rating=2,
        session_id="session-1",
        assistant_response="You receive 20 days.",
    )

    assert ticket["employee_id"] == "emp-001"
    assert ticket["employee_email"] == "employee@company.com"
    assert ticket["title"] == "How many leave days do I get?"
    assert ticket["feedback"] == "The answer was incomplete."
    assert ticket["rating"] == 2
    assert ticket["status"] == "open"
    assert ticket["ticket_id"]
    assert ticket["updated_at"]
    mock_collection.insert_one.assert_called_once()


@patch("app.services.ticket_store.get_tickets_collection")
def test_respond_and_close_ticket(mock_get_collection):
    from app.services.ticket_store import close_ticket, respond_to_ticket

    mock_collection = MagicMock()
    mock_get_collection.return_value = mock_collection
    mock_collection.find_one.side_effect = [
        {
            "ticket_id": "ticket-1",
            "employee_email": "employee@company.com",
            "status": "open",
            "created_at": "2026-06-11T00:00:00+00:00",
            "updated_at": "2026-06-11T00:00:00+00:00",
        },
        {
            "ticket_id": "ticket-1",
            "employee_email": "employee@company.com",
            "status": "responded",
            "hr_response": "Please check the handbook.",
            "created_at": "2026-06-11T00:00:00+00:00",
            "updated_at": "2026-06-11T00:00:00+00:00",
        },
        {
            "ticket_id": "ticket-1",
            "employee_email": "employee@company.com",
            "status": "responded",
            "hr_response": "Please check the handbook.",
            "created_at": "2026-06-11T00:00:00+00:00",
            "updated_at": "2026-06-11T00:00:00+00:00",
        },
        {
            "ticket_id": "ticket-1",
            "employee_email": "employee@company.com",
            "status": "closed",
            "hr_response": "Please check the handbook.",
            "created_at": "2026-06-11T00:00:00+00:00",
            "updated_at": "2026-06-11T00:00:00+00:00",
        },
    ]

    responded = respond_to_ticket(ticket_id="ticket-1", hr_response="Please check the handbook.")
    assert responded["status"] == "responded"
    assert responded["hr_response"] == "Please check the handbook."

    closed = close_ticket(ticket_id="ticket-1", employee_email="employee@company.com")
    assert closed["status"] == "closed"


def test_submit_ticket_requires_auth(client):
    response = client.post(
        "/api/tickets",
        json={
            "title": "Question",
            "feedback": "Needs help",
            "rating": 3,
        },
    )
    assert response.status_code == 401


@patch("app.api.routes.tickets.create_ticket")
def test_submit_ticket_employee(mock_create_ticket, client):
    mock_create_ticket.return_value = {
        "ticket_id": "ticket-1",
        "employee_id": "emp-001",
        "employee_email": "employee@company.com",
        "session_id": "session-1",
        "title": "Question",
        "feedback": "Needs help",
        "rating": 3,
        "assistant_response": "Answer",
        "hr_response": None,
        "employee_comment": None,
        "status": "open",
        "created_at": "2026-06-11T00:00:00+00:00",
        "updated_at": "2026-06-11T00:00:00+00:00",
    }

    login = client.post(
        "/api/auth/login",
        json={"email": "employee@company.com", "password": "emppass"},
    )
    token = login.json()["access_token"]

    response = client.post(
        "/api/tickets",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "employee_id": "emp-001",
            "session_id": "session-1",
            "title": "Question",
            "feedback": "Needs help",
            "rating": 3,
            "assistant_response": "Answer",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ticket_id"] == "ticket-1"
    assert body["employee_email"] == "employee@company.com"
    mock_create_ticket.assert_called_once()


def test_submit_ticket_invalid_rating(client):
    login = client.post(
        "/api/auth/login",
        json={"email": "employee@company.com", "password": "emppass"},
    )
    token = login.json()["access_token"]

    response = client.post(
        "/api/tickets",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Question",
            "feedback": "Needs help",
            "rating": 6,
        },
    )
    assert response.status_code == 422


@patch("app.api.routes.tickets.list_active_tickets_for_user")
def test_list_my_open_tickets(mock_list_tickets, client):
    mock_list_tickets.return_value = [
        {
            "ticket_id": "ticket-1",
            "employee_id": "emp-001",
            "employee_email": "employee@company.com",
            "session_id": "session-1",
            "title": "Question",
            "feedback": "Needs help",
            "rating": 3,
            "assistant_response": "Answer",
            "hr_response": None,
            "employee_comment": None,
            "status": "open",
            "created_at": "2026-06-11T00:00:00+00:00",
            "updated_at": "2026-06-11T00:00:00+00:00",
        }
    ]

    login = client.post(
        "/api/auth/login",
        json={"email": "employee@company.com", "password": "emppass"},
    )
    token = login.json()["access_token"]

    response = client.get(
        "/api/tickets/mine",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["tickets"]) == 1
    assert body["tickets"][0]["ticket_id"] == "ticket-1"
    mock_list_tickets.assert_called_once_with(employee_email="employee@company.com")


def test_list_my_open_tickets_requires_auth(client):
    response = client.get("/api/tickets/mine")
    assert response.status_code == 401


@patch("app.api.routes.tickets.list_all_tickets")
def test_list_all_tickets_admin(mock_list_all, client):
    mock_list_all.return_value = [
        {
            "ticket_id": "ticket-1",
            "employee_id": "emp-001",
            "employee_email": "employee@company.com",
            "session_id": None,
            "title": "Question",
            "feedback": "Needs help",
            "rating": 3,
            "assistant_response": None,
            "hr_response": None,
            "employee_comment": None,
            "status": "open",
            "created_at": "2026-06-11T00:00:00+00:00",
            "updated_at": "2026-06-11T00:00:00+00:00",
        }
    ]

    login = client.post(
        "/api/auth/login",
        json={"email": "hr@company.com", "password": "hrpass"},
    )
    token = login.json()["access_token"]

    response = client.get("/api/tickets", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert len(response.json()["tickets"]) == 1


@patch("app.api.routes.tickets.respond_to_ticket")
def test_hr_respond_to_ticket(mock_respond, client):
    mock_respond.return_value = {
        "ticket_id": "ticket-1",
        "employee_id": "emp-001",
        "employee_email": "employee@company.com",
        "session_id": None,
        "title": "Question",
        "feedback": "Needs help",
        "rating": 3,
        "assistant_response": None,
        "hr_response": "HR answer",
        "employee_comment": None,
        "status": "responded",
        "created_at": "2026-06-11T00:00:00+00:00",
        "updated_at": "2026-06-11T00:00:00+00:00",
    }

    login = client.post(
        "/api/auth/login",
        json={"email": "hr@company.com", "password": "hrpass"},
    )
    token = login.json()["access_token"]

    response = client.patch(
        "/api/tickets/ticket-1/respond",
        headers={"Authorization": f"Bearer {token}"},
        json={"hr_response": "HR answer"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "responded"


@patch("app.api.routes.tickets.add_employee_comment")
def test_employee_comment_on_ticket(mock_comment, client):
    mock_comment.return_value = {
        "ticket_id": "ticket-1",
        "employee_id": "emp-001",
        "employee_email": "employee@company.com",
        "session_id": None,
        "title": "Question",
        "feedback": "Needs help",
        "rating": 3,
        "assistant_response": None,
        "hr_response": "HR answer",
        "employee_comment": "Still unclear",
        "status": "open",
        "created_at": "2026-06-11T00:00:00+00:00",
        "updated_at": "2026-06-11T00:00:00+00:00",
    }

    login = client.post(
        "/api/auth/login",
        json={"email": "employee@company.com", "password": "emppass"},
    )
    token = login.json()["access_token"]

    response = client.patch(
        "/api/tickets/ticket-1/comment",
        headers={"Authorization": f"Bearer {token}"},
        json={"comment": "Still unclear"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "open"
