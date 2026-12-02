from .middleware import modulo_activo as _modulo_activo


def modulo_activo(request):
    """Exposes `modulo_activo` ("SIGA" or "INTELIGENCIA", issue #38) so the base
    template renders only that module's header and navigation."""
    return {"modulo_activo": _modulo_activo(request)}
