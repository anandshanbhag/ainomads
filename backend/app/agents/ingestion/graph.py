from langgraph.graph import END, START, StateGraph

from app.agents.ingestion.nodes import (
    clean_chunk_node,
    embed_node,
    metadata_node,
    store_node,
    textract_node,
)
from app.agents.ingestion.state import IngestionState


def build_ingestion_graph():
    graph = StateGraph(IngestionState)

    graph.add_node("textract", textract_node)
    graph.add_node("clean_chunk", clean_chunk_node)
    graph.add_node("metadata", metadata_node)
    graph.add_node("embed", embed_node)
    graph.add_node("store_mongodb", store_node)

    graph.add_edge(START, "textract")
    graph.add_edge("textract", "clean_chunk")
    graph.add_edge("clean_chunk", "metadata")
    graph.add_edge("metadata", "embed")
    graph.add_edge("embed", "store_mongodb")
    graph.add_edge("store_mongodb", END)

    return graph.compile()


ingestion_graph = build_ingestion_graph()


def run_ingestion_pipeline(
    *,
    job_id: str,
    s3_bucket: str,
    s3_key: str,
    policy_id: str,
    filename: str,
    uploaded_by: str,
    version: int = 1,
) -> IngestionState:
    return ingestion_graph.invoke(
        {
            "job_id": job_id,
            "s3_bucket": s3_bucket,
            "s3_key": s3_key,
            "policy_id": policy_id,
            "version": version,
            "filename": filename,
            "uploaded_by": uploaded_by,
            "pipeline_steps": [],
        }
    )
