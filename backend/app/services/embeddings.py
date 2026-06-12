import json

import boto3

from app.config import settings
from app.services.aws_clients import aws_client_kwargs

_bedrock_client = None


def get_bedrock_client():
    global _bedrock_client
    if _bedrock_client is None:
        _bedrock_client = boto3.client("bedrock-runtime", **aws_client_kwargs())
    return _bedrock_client


def embed_texts(texts: list[str]) -> list[list[float]]:
    client = get_bedrock_client()
    embeddings: list[list[float]] = []

    for text in texts:
        body = json.dumps(
            {
                "inputText": text,
                "dimensions": settings.bedrock_embed_dimensions,
                "normalize": True,
            }
        )
        response = client.invoke_model(
            modelId=settings.bedrock_embed_model_id,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
        payload = json.loads(response["body"].read())
        embeddings.append(payload["embedding"])

    return embeddings


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
