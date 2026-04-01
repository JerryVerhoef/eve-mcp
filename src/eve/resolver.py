from eve.esi.names import NameResolver

_resolver: NameResolver | None = None


def get_resolver() -> NameResolver:
    if _resolver is None:
        raise RuntimeError("NameResolver not initialized")
    return _resolver
