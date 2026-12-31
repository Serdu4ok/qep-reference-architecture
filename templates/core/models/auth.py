from datetime import datetime
from typing import Optional

from core.models.base_entity import BaseEntity


class LoginParams(BaseEntity):
    username: str
    password: str
    expires_in_mins: Optional[int] = None


class AuthSession(BaseEntity):
    """What the backend returns from /auth/login and /auth/refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_at: datetime
    username: str
