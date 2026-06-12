from app.config import settings


def aws_client_kwargs() -> dict[str, str]:
    kwargs: dict[str, str] = {"region_name": settings.aws_region}

    access_key = settings.aws_access_key_id.strip()
    secret_key = settings.aws_secret_access_key.strip()
    session_token = settings.aws_session_token.strip()

    if not access_key or not secret_key:
        return kwargs

    if access_key.startswith("ASIA") and not session_token:
        return kwargs

    kwargs["aws_access_key_id"] = access_key
    kwargs["aws_secret_access_key"] = secret_key
    if session_token:
        kwargs["aws_session_token"] = session_token

    return kwargs
