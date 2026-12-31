from cachetools import TTLCache

from src.decorators import singleton

MINUTE = 60
HALF_HOUR = MINUTE * 30
HOUR = MINUTE * 60
THREE_HOURS = MINUTE * 180


@singleton
class AuthCache:
    """
    TTL-based token store keyed by user role string.

    The singleton ensures every component in the process shares
    the same cache, so one login serves every run for that user. The
    order flow's Login step uses it (keyed by username) and re-checks
    a cached token with /auth/me before trusting it. The 30-minute TTL
    must stay shorter than the backend's token lifetime (60 minutes on
    the demo backend).

    Usage:
        cache = AuthCache()
        cache.set("admin", token_dict)
        token = cache.get("admin")
    """

    def __init__(self) -> None:
        self._cache: TTLCache = TTLCache(maxsize=10, ttl=HALF_HOUR)

    def get(self, role: str) -> dict | None:
        return self._cache.get(role)

    def set(self, role: str, token: dict) -> None:
        self._cache[role] = token

    def clear(self, role: str | None = None) -> None:
        if role:
            self._cache.pop(role, None)
        else:
            self._cache.clear()

    def status(self) -> dict:
        return {
            "size": len(self._cache),
            "maxsize": self._cache.maxsize,
            "ttl": self._cache.ttl,
            "keys": list(self._cache.keys()),
        }


@singleton
class EntityCache:
    """
    TTL-based cache for any entity data, keyed by role string.

    Use this to avoid re-fetching expensive setup entities
    (e.g. pre-seeded users, organisations) within a session.
    """

    def __init__(self) -> None:
        self._cache: TTLCache = TTLCache(maxsize=5, ttl=THREE_HOURS)

    def get(self, role: str) -> dict:
        if role not in self._cache:
            self._cache[role] = {}
        return self._cache[role]

    def clear(self, role: str | None = None) -> None:
        if role:
            self._cache.pop(role, None)
        else:
            self._cache.clear()


@singleton
class StaticCache:
    """
    TTL-based cache for static / reference data (lookups, enums
    fetched from the API). Keyed by role string. The order flow's
    LoadCatalog step keeps the product list here.
    """

    def __init__(self) -> None:
        self._cache: TTLCache = TTLCache(maxsize=5, ttl=THREE_HOURS)

    def get(self, role: str) -> dict:
        if role not in self._cache:
            self._cache[role] = {}
        return self._cache[role]

    def clear(self, role: str | None = None) -> None:
        if role:
            self._cache.pop(role, None)
        else:
            self._cache.clear()
