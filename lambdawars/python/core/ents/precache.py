"""Server-side per-map precache deduplication helpers."""
from functools import wraps
from core.dispatch import receiver
from core.signals import postlevelshutdown

if '_precached_keys' not in globals():
    _precached_keys = set()


@receiver(postlevelshutdown)
def _ClearPrecacheCache(sender, **kwargs):
    _precached_keys.clear()


def PrecacheOnce(ent, key=None):
    """Run ent.Precache() once per map for the given cache key.

    Args:
        ent: Entity instance whose Precache() method should run.
        key: Optional hashable cache key. Defaults to ent.__class__.
    """
    cache_key = key if key is not None else ent.__class__
    if cache_key in _precached_keys:
        return False
    ent.Precache()
    _precached_keys.add(cache_key)
    return True


def precache_once(fn):
    """Decorator to run an entity Precache() method at most once per map.

    Args:
        fn: Precache method taking (self,).
    """
    @wraps(fn)
    def wrapper(self):
        cache_key = (fn.__qualname__, self.__class__)
        if cache_key in _precached_keys:
            return
        fn(self)
        _precached_keys.add(cache_key)
    return wrapper
