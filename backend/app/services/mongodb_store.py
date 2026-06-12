from datetime import UTC, datetime

from pymongo import MongoClient

from app.config import settings

_mongo_client: MongoClient | None = None


def get_mongo_client() -> MongoClient:
    global _mongo_client
    if _mongo_client is None:
        if not settings.mongodb_uri:
            raise RuntimeError("MONGODB_URI is not configured")
        _mongo_client = MongoClient(settings.mongodb_uri)
    return _mongo_client


def get_chunks_collection():
    client = get_mongo_client()
    return client[settings.mongodb_db_name][settings.mongodb_collection]


def store_policy_chunks(*, policy_id: str, documents: list[dict]) -> int:
    collection = get_chunks_collection()
    collection.delete_many({"policy_id": policy_id, "status": "active"})
    if not documents:
        return 0

    payload = []
    for document in documents:
        record = dict(document)
        record["indexed_at"] = record.get("indexed_at") or datetime.now(UTC)
        payload.append(record)

    result = collection.insert_many(payload)
    return len(result.inserted_ids)


def _build_search_filter(*, region: str | None) -> dict:
    clauses: list[dict] = [{"status": {"$eq": "active"}}]
    if region:
        clauses.append({"region": {"$in": [region, "GLOBAL"]}})
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _project_chunk(document: dict) -> dict:
    return {
        "chunk_id": document.get("chunk_id", ""),
        "policy_id": document.get("policy_id", ""),
        "version": document.get("version"),
        "text": document.get("text", ""),
        "section_title": document.get("section_title", ""),
        "source_filename": document.get("source_filename", ""),
        "s3_key": document.get("s3_key", ""),
        "region": document.get("region", ""),
        "score": document.get("score", 0.0),
    }


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = sum(a * a for a in left) ** 0.5
    right_norm = sum(b * b for b in right) ** 0.5
    if not left_norm or not right_norm:
        return 0.0
    return dot / (left_norm * right_norm)


def _fallback_similarity_search(
    *,
    query_vector: list[float],
    region: str | None,
    limit: int,
) -> list[dict]:
    collection = get_chunks_collection()
    query = {"status": "active"}
    if region:
        query["region"] = {"$in": [region, "GLOBAL"]}

    ranked: list[tuple[float, dict]] = []
    for document in collection.find(query, {"embedding": 1, "text": 1, "chunk_id": 1, "policy_id": 1, "version": 1, "section_title": 1, "source_filename": 1, "s3_key": 1, "region": 1}):
        embedding = document.get("embedding")
        if not embedding:
            continue
        score = _cosine_similarity(query_vector, embedding)
        ranked.append((score, document))

    ranked.sort(key=lambda item: item[0], reverse=True)
    results: list[dict] = []
    for score, document in ranked[:limit]:
        chunk = _project_chunk(document)
        chunk["score"] = score
        results.append(chunk)
    return results


def search_policy_chunks(
    *,
    query_vector: list[float],
    region: str | None = None,
    limit: int | None = None,
    num_candidates: int | None = None,
) -> list[dict]:
    top_k = limit or settings.rag_top_k
    candidates = num_candidates or settings.rag_num_candidates
    collection = get_chunks_collection()

    pipeline = [
        {
            "$vectorSearch": {
                "index": settings.mongodb_vector_index,
                "path": "embedding",
                "queryVector": query_vector,
                "numCandidates": max(candidates, top_k),
                "limit": top_k,
                "filter": _build_search_filter(region=region),
            }
        },
        {
            "$project": {
                "_id": 0,
                "chunk_id": 1,
                "policy_id": 1,
                "version": 1,
                "text": 1,
                "section_title": 1,
                "source_filename": 1,
                "s3_key": 1,
                "region": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]

    try:
        return [_project_chunk(document) for document in collection.aggregate(pipeline)]
    except Exception:
        return _fallback_similarity_search(
            query_vector=query_vector,
            region=region,
            limit=top_k,
        )
