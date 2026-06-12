
from app.config import settings
from app.services.embeddings import get_bedrock_client


def _resolve_chat_model_id(model_id: str) -> str:
    if model_id.startswith(("us.", "eu.", "jp.", "global.", "arn:")):
        return model_id

    region = settings.aws_region
    if model_id == "amazon.nova-2-lite-v1:0":
        if region.startswith("us-"):
            return "us.amazon.nova-2-lite-v1:0"
        if region.startswith("eu-"):
            return "eu.amazon.nova-2-lite-v1:0"
        if region.startswith("ap-northeast"):
            return "jp.amazon.nova-2-lite-v1:0"
        return "global.amazon.nova-2-lite-v1:0"

    return model_id


def _format_context(chunks: list[dict]) -> str:
    sections: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        title = chunk.get("section_title") or chunk.get("policy_id") or f"Source {index}"
        sections.append(f"[{index}] {title}\n{chunk.get('text', '').strip()}")
    return "\n\n".join(sections)


def _format_citations(chunks: list[dict]) -> list[dict]:
    citations: list[dict] = []
    for chunk in chunks:
        citations.append(
            {
                "chunk_id": chunk.get("chunk_id", ""),
                "policy_id": chunk.get("policy_id", ""),
                "section_title": chunk.get("section_title", ""),
                "source_filename": chunk.get("source_filename", ""),
                "s3_key": chunk.get("s3_key", ""),
                "score": chunk.get("score", 0.0),
            }
        )
    return citations


def _template_response(query: str, chunks: list[dict]) -> str:
    if not chunks:
        return (
            "I could not find any matching HR policy content for your question. "
            "Please rephrase your question or contact HR for assistance."
        )

    intro = "Here is what I found in the HR policy documents:\n\n"
    body = "\n\n".join(
        f"- {chunk.get('section_title') or chunk.get('policy_id')}: {chunk.get('text', '').strip()}"
        for chunk in chunks
    )
    sources = ", ".join(
        {
            chunk.get("source_filename") or chunk.get("policy_id")
            for chunk in chunks
            if chunk.get("source_filename") or chunk.get("policy_id")
        }
    )
    footer = f"\n\nSources: {sources}" if sources else ""
    return f"{intro}{body}{footer}"


def generate_rag_response(*, query: str, chunks: list[dict]) -> tuple[str, list[dict]]:
    citations = _format_citations(chunks)
    model_id = settings.bedrock_chat_model_id.strip()
    if not model_id or not chunks:
        return _template_response(query, chunks), citations

    prompt = (
        "You are an HR support assistant. Answer the employee question using only the "
        "provided policy excerpts. If the excerpts do not contain enough information, "
        "say so clearly. Cite source numbers like [1] when referencing excerpts.\n\n"
        f"Question:\n{query}\n\nPolicy excerpts:\n{_format_context(chunks)}"
    )

    client = get_bedrock_client()
    response = client.converse(
        modelId=_resolve_chat_model_id(model_id),
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 800, "temperature": 0.2},
    )

    output = response.get("output", {})
    message = output.get("message", {})
    content = message.get("content", [])
    text_parts = [block.get("text", "") for block in content if block.get("text")]
    answer = "\n".join(part.strip() for part in text_parts if part.strip())
    if not answer:
        return _template_response(query, chunks), citations
    return answer, citations
