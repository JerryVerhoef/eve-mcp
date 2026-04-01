from eve.esi.names import NameResolver

_resolver: NameResolver | None = None


def get_resolver() -> NameResolver:
    if _resolver is None:
        raise RuntimeError("NameResolver not initialized")
    return _resolver


def set_resolver(instance: NameResolver) -> None:
    global _resolver
    _resolver = instance
