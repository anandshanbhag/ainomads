from app.config import settings
from app.services.embeddings import embed_query
from app.services.mongodb_store import search_policy_chunks


def retrieve_policy_chunks(
    query: str,
    *,
    region: str | None = None,
    limit: int | None = None,
) -> list[dict]:
    query_vector = embed_query(query)
    return search_policy_chunks(
        query_vector=query_vector,
        region=region,
        limit=limit or settings.rag_top_k,
    )
