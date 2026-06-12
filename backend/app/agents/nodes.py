from app.agents.state import GraphState, latest_user_message
from app.services.employee import get_employee
from app.services.llm import generate_rag_response
from app.services.retrieval import retrieve_policy_chunks
from app.services.ticket_agent import (
    find_related_tickets,
    format_related_tickets_section,
    format_ticket_inquiry_response,
    is_ticket_inquiry,
)
from app.services.ticket_store import list_all_tickets


def query_node(state: GraphState) -> dict:
    path = list(state.get("agent_path", []))
    path.append("query")
    query = latest_user_message(state.get("messages", []))
    is_hr_admin = state.get("is_hr_admin", False)
    route = "ticket" if is_hr_admin and is_ticket_inquiry(query) else "policy"
    return {
        "agent_path": path,
        "user_query": query,
        "route": route,
    }


def ticket_node(state: GraphState) -> dict:
    path = list(state.get("agent_path", []))
    path.append("ticket")

    is_hr_admin = state.get("is_hr_admin", False)
    query = state.get("user_query") or latest_user_message(state.get("messages", []))
    if not is_hr_admin:
        return {
            "agent_path": path,
            "draft_response": (
                "Support ticket details are available to HR users in chat."
            ),
        }

    tickets = list_all_tickets()
    response = format_ticket_inquiry_response(query, tickets, for_hr=True)
    return {
        "agent_path": path,
        "draft_response": response,
        "related_tickets": [],
    }


def ticket_context_node(state: GraphState) -> dict:
    path = list(state.get("agent_path", []))
    path.append("ticket_context")

    is_hr_admin = state.get("is_hr_admin", False)
    query = state.get("user_query", "")
    draft_response = state.get("draft_response", "")
    if not is_hr_admin or not query.strip():
        return {"agent_path": path, "related_tickets": []}

    tickets = list_all_tickets()
    related = find_related_tickets(
        query=query,
        tickets=tickets,
        session_id=state.get("session_id"),
    )
    if not related:
        return {"agent_path": path, "related_tickets": []}

    return {
        "agent_path": path,
        "draft_response": draft_response + format_related_tickets_section(related, for_hr=True),
        "related_tickets": related,
    }


def retriever_node(state: GraphState) -> dict:
    path = list(state.get("agent_path", []))
    path.append("retriever")

    employee = get_employee(state["employee_id"])
    region = employee.region if employee else None
    query = state.get("user_query") or latest_user_message(state.get("messages", []))
    chunks = retrieve_policy_chunks(query, region=region) if query.strip() else []

    return {
        "agent_path": path,
        "user_query": query,
        "retrieved_chunks": chunks,
    }


def resolution_node(state: GraphState) -> dict:
    path = list(state.get("agent_path", []))
    path.append("resolution")

    query = state.get("user_query", "")
    chunks = list(state.get("retrieved_chunks", []))
    response, citations = generate_rag_response(query=query, chunks=chunks)

    return {
        "agent_path": path,
        "draft_response": response,
        "citations": citations,
    }
