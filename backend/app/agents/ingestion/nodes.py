from app.agents.ingestion.state import IngestionState
from app.services.embeddings import embed_texts
from app.services.mongodb_store import store_policy_chunks
from app.services.text_processing import chunk_text, clean_text, enrich_chunks
from app.services.textract import extract_text_from_s3


def _append_step(state: IngestionState, step: str) -> list[str]:
    steps = list(state.get("pipeline_steps", []))
    steps.append(step)
    return steps


def textract_node(state: IngestionState) -> dict:
    raw_text = extract_text_from_s3(bucket=state["s3_bucket"], key=state["s3_key"])
    return {
        "raw_text": raw_text,
        "pipeline_steps": _append_step(state, "textract"),
    }


def clean_chunk_node(state: IngestionState) -> dict:
    cleaned_text = clean_text(state.get("raw_text", ""))
    chunks = chunk_text(cleaned_text)
    return {
        "cleaned_text": cleaned_text,
        "chunks": chunks,
        "pipeline_steps": _append_step(state, "clean_chunk"),
    }


def metadata_node(state: IngestionState) -> dict:
    chunk_documents = enrich_chunks(
        state.get("chunks", []),
        policy_id=state["policy_id"],
        version=state.get("version", 1),
        filename=state["filename"],
        s3_key=state["s3_key"],
        uploaded_by=state["uploaded_by"],
    )
    return {
        "chunk_documents": chunk_documents,
        "pipeline_steps": _append_step(state, "metadata"),
    }


def embed_node(state: IngestionState) -> dict:
    documents = list(state.get("chunk_documents", []))
    texts = [document["text"] for document in documents]
    embeddings = embed_texts(texts)

    for document, embedding in zip(documents, embeddings, strict=True):
        document["embedding"] = embedding

    return {
        "chunk_documents": documents,
        "pipeline_steps": _append_step(state, "embed"),
    }


def store_node(state: IngestionState) -> dict:
    chunk_count = store_policy_chunks(
        policy_id=state["policy_id"],
        documents=state.get("chunk_documents", []),
    )
    return {
        "chunk_count": chunk_count,
        "pipeline_steps": _append_step(state, "store_mongodb"),
    }
