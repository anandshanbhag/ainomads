from langgraph.graph import END, START, StateGraph

from app.agents.nodes import (
    query_node,
    resolution_node,
    retriever_node,
    ticket_context_node,
    ticket_node,
)
from app.agents.state import GraphState, passthrough_node

AGENT_NODES = [
    "query",
    "retriever",
    "resolution",
    "ticket_context",
    "compliance",
    "monitoring",
    "feedback",
]

TICKET_AGENT_NODES = [
    "query",
    "ticket",
    "compliance",
    "monitoring",
    "feedback",
]


def route_after_query(state: GraphState) -> str:
    if state.get("route") == "ticket":
        return "ticket"
    return "retriever"


def build_graph():
    graph = StateGraph(GraphState)

    graph.add_node("query", query_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("resolution", resolution_node)
    graph.add_node("ticket", ticket_node)
    graph.add_node("ticket_context", ticket_context_node)

    for name in AGENT_NODES[4:]:
        graph.add_node(name, passthrough_node(name))

    graph.add_edge(START, "query")
    graph.add_conditional_edges("query", route_after_query, {"retriever": "retriever", "ticket": "ticket"})
    graph.add_edge("retriever", "resolution")
    graph.add_edge("resolution", "ticket_context")
    graph.add_edge("ticket_context", "compliance")
    graph.add_edge("ticket", "compliance")
    for index in range(4, len(AGENT_NODES) - 1):
        graph.add_edge(AGENT_NODES[index], AGENT_NODES[index + 1])
    graph.add_edge(AGENT_NODES[-1], END)

    return graph.compile()


hr_support_graph = build_graph()
