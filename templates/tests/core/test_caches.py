"""Tiered caches (ADR 0005) — singletons, so reset them around tests."""

import pytest

from core.cache.auth_cache import AuthCache, EntityCache, StaticCache


@pytest.fixture(autouse=True)
def clear_caches():
    for cache in (AuthCache(), EntityCache(), StaticCache()):
        cache.clear()
    yield
    for cache in (AuthCache(), EntityCache(), StaticCache()):
        cache.clear()


def test_each_cache_is_a_process_wide_singleton():
    assert AuthCache() is AuthCache()
    assert EntityCache() is EntityCache()
    assert AuthCache() is not EntityCache()


def test_auth_cache_set_get_and_clear_by_role():
    cache = AuthCache()
    cache.set("admin", {"token": "a"})
    cache.set("viewer", {"token": "v"})

    cache.clear("admin")

    assert cache.get("admin") is None
    assert cache.get("viewer") == {"token": "v"}


def test_auth_cache_status_reports_keys_and_ttl():
    AuthCache().set("admin", {"token": "a"})

    status = AuthCache().status()

    assert status["keys"] == ["admin"]
    assert status["ttl"] == 30 * 60


def test_auth_tier_expires_sooner_than_entity_and_static_tiers():
    auth_ttl = AuthCache()._cache.ttl

    assert auth_ttl < EntityCache()._cache.ttl
    assert auth_ttl < StaticCache()._cache.ttl


def test_entity_cache_creates_a_mutable_bucket_per_role():
    bucket = EntityCache().get("admin")
    bucket["user_id"] = 1

    assert EntityCache().get("admin") == {"user_id": 1}
    assert EntityCache().get("viewer") == {}
