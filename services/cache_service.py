import time

_cache: dict = {}


def cache_set(key: str, value, ttl_seconds: int = 3600):
    _cache[key] = {"value": value, "expires_at": time.time() + ttl_seconds}


def cache_get(key: str):
    entry = _cache.get(key)
    if entry is None:
        return None
    if time.time() > entry["expires_at"]:
        del _cache[key]
        return None
    return entry["value"]


def cache_clear():
    _cache.clear()
