from app.services.llm import _resolve_chat_model_id


def test_resolve_nova_inference_profile_for_us_region(monkeypatch):
    monkeypatch.setattr("app.services.llm.settings.aws_region", "us-east-1")
    assert _resolve_chat_model_id("amazon.nova-2-lite-v1:0") == "us.amazon.nova-2-lite-v1:0"


def test_resolve_inference_profile_passthrough():
    assert _resolve_chat_model_id("us.amazon.nova-2-lite-v1:0") == "us.amazon.nova-2-lite-v1:0"
