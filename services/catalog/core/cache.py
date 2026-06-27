"""
Version-namespaced caching.

Why: invalidating individual product/list cache keys on every write is fiddly
(the list is cached under many query-string permutations). Instead every cache
key embeds a global version number; bumping that number on any write instantly
invalidates the whole namespace, and stale keys simply expire on their TTL. One
counter, correct invalidation, no key bookkeeping.
"""
from django.core.cache import cache

VERSION_KEY = "catalog:cache-version"


def cache_version():
    ver = cache.get(VERSION_KEY)
    if ver is None:
        cache.set(VERSION_KEY, 1, timeout=None)
        return 1
    return ver


def bump_cache_version():
    try:
        cache.incr(VERSION_KEY)
    except ValueError:
        # Key didn't exist yet — initialise it.
        cache.set(VERSION_KEY, 1, timeout=None)
