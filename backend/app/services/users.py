from dataclasses import dataclass

import bcrypt


@dataclass(frozen=True)
class User:
    email: str
    password_hash: str
    role: str
    persona: str
    display_name: str


_USERS: tuple[User, ...] = (
    User(
        email="hr@company.com",
        password_hash="$2b$12$uFeGMNxdFLu2Q70uAQQPmeg.Yima0s4/4Uf.BSTnLACd8eopoBp.K",
        role="admin",
        persona="hr_admin",
        display_name="HR / Admin",
    ),
    User(
        email="employee@company.com",
        password_hash="$2b$12$IfyQeYLooZrH3MnUQ5pi0uOy0FUQNnm21Ugs4Ji1LAbraqnJ8Fi.i",
        role="employee",
        persona="employee",
        display_name="Employee",
    ),
)


def get_user_by_email(email: str) -> User | None:
    normalized = email.strip().lower()
    for user in _USERS:
        if user.email == normalized:
            return user
    return None


def authenticate_user(email: str, password: str) -> User | None:
    user = get_user_by_email(email)
    if user is None:
        return None
    if not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
        return None
    return user
