from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.routes.auth import UserResponse, get_current_user
from app.services.auth import decode_access_token
from app.services.users import get_user_by_email

security = HTTPBearer(auto_error=False)


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> UserResponse | None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        return None

    user = get_user_by_email(payload.get("sub", ""))
    if user is None:
        return None

    return UserResponse(
        email=user.email,
        role=user.role,
        persona=user.persona,
        display_name=user.display_name,
    )


def require_admin(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user
