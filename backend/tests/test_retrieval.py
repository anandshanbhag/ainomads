from app.services.mongodb_store import _cosine_similarity, search_policy_chunks


def test_cosine_similarity():
    assert _cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert _cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0


def test_search_policy_chunks_fallback(monkeypatch):
    class FakeCursor:
        def __init__(self, documents):
            self.documents = documents

        def __iter__(self):
            return iter(self.documents)

    class FakeCollection:
        def aggregate(self, pipeline):
            raise RuntimeError("vector index unavailable")

        def find(self, query, projection):
            return FakeCursor(
                [
                    {
                        "chunk_id": "leave-v1-0000",
                        "policy_id": "leave",
                        "text": "Employees receive 20 days of paid leave.",
                        "section_title": "Annual Leave",
                        "source_filename": "leave.pdf",
                        "region": "GLOBAL",
                        "embedding": [1.0, 0.0],
                    },
                    {
                        "chunk_id": "payroll-v1-0000",
                        "policy_id": "payroll",
                        "text": "Payroll runs on the last business day.",
                        "section_title": "Payroll Schedule",
                        "source_filename": "payroll.pdf",
                        "region": "GLOBAL",
                        "embedding": [0.0, 1.0],
                    },
                ]
            )

    monkeypatch.setattr(
        "app.services.mongodb_store.get_chunks_collection",
        lambda: FakeCollection(),
    )

    results = search_policy_chunks(query_vector=[1.0, 0.0], limit=1)
    assert len(results) == 1
    assert results[0]["policy_id"] == "leave"
    assert results[0]["score"] > 0.9
