import os
from unittest.mock import patch

from app.services.tracing import configure_tracing, tracing_enabled, tracing_status


def test_configure_tracing_sets_langsmith_env(monkeypatch):
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.delenv("LANGSMITH_ENDPOINT", raising=False)

    with patch("app.services.tracing.settings") as mock_settings:
        mock_settings.langsmith_tracing = True
        mock_settings.langsmith_api_key = "test-key"
        mock_settings.langsmith_project = "ainomads"
        mock_settings.langsmith_endpoint = "https://api.smith.langchain.com"
        configure_tracing()

    assert os.environ["LANGSMITH_TRACING"] == "true"
    assert os.environ["LANGSMITH_TRACING_V2"] == "true"
    assert os.environ["LANGSMITH_API_KEY"] == "test-key"
    assert os.environ["LANGSMITH_PROJECT"] == "ainomads"
    assert os.environ["LANGSMITH_ENDPOINT"] == "https://api.smith.langchain.com"
    assert os.environ["LANGCHAIN_TRACING_V2"] == "true"


def test_configure_tracing_disables_when_missing_key(monkeypatch):
    with patch("app.services.tracing.settings") as mock_settings:
        mock_settings.langsmith_tracing = True
        mock_settings.langsmith_api_key = ""
        mock_settings.langsmith_project = "ainomads"
        mock_settings.langsmith_endpoint = "https://api.smith.langchain.com"
        configure_tracing()

    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert "LANGCHAIN_TRACING_V2" not in os.environ


def test_tracing_status():
    with patch("app.services.tracing.settings") as mock_settings:
        mock_settings.langsmith_tracing = True
        mock_settings.langsmith_api_key = "test-key"
        mock_settings.langsmith_project = "ainomads"
        mock_settings.langsmith_endpoint = "https://api.smith.langchain.com"

        assert tracing_enabled() is True
        status = tracing_status()
        assert status["enabled"] is True
        assert status["project"] == "ainomads"
        assert status["endpoint"] == "https://api.smith.langchain.com"
        assert status["api_key_configured"] is True
