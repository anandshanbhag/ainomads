import os

from app.config import settings

DEFAULT_LANGSMITH_ENDPOINT = "https://api.smith.langchain.com"


def configure_tracing() -> None:
    if settings.langsmith_tracing and settings.langsmith_api_key:
        endpoint = settings.langsmith_endpoint.strip() or DEFAULT_LANGSMITH_ENDPOINT
        project = settings.langsmith_project.strip() or "default"

        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_TRACING_V2"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGSMITH_PROJECT"] = project
        os.environ["LANGSMITH_ENDPOINT"] = endpoint

        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
        os.environ["LANGCHAIN_PROJECT"] = project
        os.environ["LANGCHAIN_ENDPOINT"] = endpoint
    else:
        os.environ["LANGSMITH_TRACING"] = "false"
        os.environ.pop("LANGCHAIN_TRACING_V2", None)


def tracing_enabled() -> bool:
    return settings.langsmith_tracing and bool(settings.langsmith_api_key)


def tracing_status() -> dict:
    endpoint = settings.langsmith_endpoint.strip() or DEFAULT_LANGSMITH_ENDPOINT
    project = settings.langsmith_project.strip() or "default"
    return {
        "enabled": tracing_enabled(),
        "project": project,
        "endpoint": endpoint,
        "api_key_configured": bool(settings.langsmith_api_key),
    }


configure_tracing()
