from unittest.mock import patch

from langchain_core.messages import HumanMessage

from app.agents.graph import AGENT_NODES, TICKET_AGENT_NODES, hr_support_graph


def _base_state(**overrides):
    state = {
        "session_id": "test-session",
        "employee_id": "emp-001",
        "is_hr_admin": False,
        "messages": [],
        "agent_path": [],
        "route": "policy",
        "user_query": "",
        "retrieved_chunks": [],
        "citations": [],
        "draft_response": "",
        "related_tickets": [],
    }
    state.update(overrides)
    return state


@patch(
    "app.agents.nodes.retrieve_policy_chunks",
    return_value=[
        {
            "chunk_id": "leave-policy-v1-0000",
            "policy_id": "leave-policy",
            "text": "Employees receive 20 days of paid leave.",
            "section_title": "Annual Leave",
            "source_filename": "leave-policy.pdf",
            "score": 0.92,
        }
    ],
)
def test_graph_rag_pipeline(mock_retrieve):
    result = hr_support_graph.invoke(_base_state())
    assert result["agent_path"] == AGENT_NODES
    mock_retrieve.assert_not_called()


@patch("app.agents.nodes.list_all_tickets", return_value=[])
@patch(
    "app.agents.nodes.retrieve_policy_chunks",
    return_value=[
        {
            "chunk_id": "leave-policy-v1-0000",
            "policy_id": "leave-policy",
            "text": "Employees receive 20 days of paid leave.",
            "section_title": "Annual Leave",
            "source_filename": "leave-policy.pdf",
            "score": 0.92,
        }
    ],
)
@patch("app.services.llm.get_bedrock_client")
def test_graph_generates_rag_response(mock_bedrock_client, mock_retrieve, mock_list_tickets):
    mock_bedrock_client.return_value.converse.return_value = {
        "output": {
            "message": {
                "content": [{"text": "You receive 20 days of paid leave per year [1]."}]
            }
        }
    }

    result = hr_support_graph.invoke(
        _base_state(
            messages=[HumanMessage(content="How many leave days do I get?")],
        )
    )

    assert result["agent_path"] == AGENT_NODES
    assert "20 days" in result["draft_response"]
    assert len(result["citations"]) == 1
    mock_retrieve.assert_called_once_with("How many leave days do I get?", region="IN")
    mock_list_tickets.assert_not_called()


@patch("app.agents.nodes.list_all_tickets")
def test_graph_routes_ticket_inquiries_to_ticket_agent_for_hr(mock_list_tickets):
    mock_list_tickets.return_value = [
        {
            "ticket_id": "ticket-123",
            "employee_id": "emp-001",
            "employee_email": "employee@company.com",
            "session_id": "session-1",
            "title": "Leave balance question",
            "feedback": "Need help",
            "rating": 2,
            "assistant_response": None,
            "hr_response": "Check section 4.",
            "employee_comment": None,
            "status": "responded",
            "created_at": "2026-06-11T10:00:00+00:00",
            "updated_at": "2026-06-11T11:00:00+00:00",
        }
    ]

    result = hr_support_graph.invoke(
        _base_state(
            is_hr_admin=True,
            messages=[HumanMessage(content="Show employee tickets")],
        )
    )

    assert result["agent_path"] == TICKET_AGENT_NODES
    assert "Leave balance question" in result["draft_response"]
    assert "employee@company.com" not in result["draft_response"]
    assert "Support response:" in result["draft_response"]


def test_graph_does_not_route_employees_to_ticket_agent():
    result = hr_support_graph.invoke(
        _base_state(
            messages=[HumanMessage(content="Show my tickets")],
        )
    )

    assert "ticket" not in result["agent_path"]
    assert result["agent_path"][0] == "query"
    assert result["agent_path"][1] == "retriever"


@patch("app.agents.nodes.list_all_tickets")
@patch(
    "app.agents.nodes.retrieve_policy_chunks",
    return_value=[
        {
            "chunk_id": "leave-policy-v1-0000",
            "policy_id": "leave-policy",
            "text": "Employees receive 20 days of paid leave.",
            "section_title": "Annual Leave",
            "source_filename": "leave-policy.pdf",
            "score": 0.92,
        }
    ],
)
@patch("app.services.llm.get_bedrock_client")
def test_graph_appends_related_tickets_for_hr_policy_answer(
    mock_bedrock_client,
    mock_retrieve,
    mock_list_tickets,
):
    mock_bedrock_client.return_value.converse.return_value = {
        "output": {
            "message": {
                "content": [{"text": "You receive 20 days of paid leave per year [1]."}]
            }
        }
    }
    mock_list_tickets.return_value = [
        {
            "ticket_id": "ticket-123",
            "employee_id": "emp-001",
            "employee_email": "employee@company.com",
            "session_id": "session-1",
            "title": "How many leave days do I get?",
            "feedback": "Need clarification",
            "rating": 2,
            "assistant_response": "20 days",
            "hr_response": "Please review section 4.",
            "employee_comment": None,
            "status": "open",
            "created_at": "2026-06-11T10:00:00+00:00",
            "updated_at": "2026-06-11T10:00:00+00:00",
        }
    ]

    result = hr_support_graph.invoke(
        _base_state(
            is_hr_admin=True,
            messages=[HumanMessage(content="How many leave days do I get?")],
        )
    )

    assert "Related employee support tickets" in result["draft_response"]
    assert len(result["related_tickets"]) == 1
    assert "employee_email" not in result["related_tickets"][0]
