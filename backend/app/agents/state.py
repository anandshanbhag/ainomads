from typing import Annotated, TypedDict

from langchain_core.messages import HumanMessage
from langgraph.graph.message import add_messages


class GraphState(TypedDict):
    session_id: str
    employee_id: str
    is_hr_admin: bool
    messages: Annotated[list, add_messages]
    agent_path: list[str]
    route: str
    user_query: str
    retrieved_chunks: list[dict]
    citations: list[dict]
    draft_response: str
    related_tickets: list[dict]


def passthrough_node(name: str):
    def node(state: GraphState) -> dict:
        path = list(state.get("agent_path", []))
        path.append(name)
        return {"agent_path": path}

    node.__name__ = name
    return node


def latest_user_message(messages: list) -> str:
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return str(message.content)
        if isinstance(message, dict) and message.get("role") == "user":
            return str(message.get("content", ""))
    return ""
