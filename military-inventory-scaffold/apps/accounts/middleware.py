"""Module isolation (issue #38, RF-28).

A user without a module must not see *anything* of it. Rather than relying
on every SIGA view remembering an extra decorator, this middleware gates by
path prefix: `/inteligencia/` needs the Log de Inteligencia module, and every
other non-exempt path belongs to SIGA. Views still carry their own role
decorators on top (`apps.accounts.permissions`).
"""
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

SESSION_KEY_MODULO = "modulo_activo"
MODULO_SIGA = "SIGA"
MODULO_INTELIGENCIA = "INTELIGENCIA"

PREFIJO_INTELIGENCIA = "/inteligencia/"

# Shared by both modules: auth/own account, module picker, PWA, health, static.
EXEMPT_PATH_PREFIXES = (
    "/cuenta/login/",
    "/cuenta/logout/",
    "/cuenta/recuperar-password/",
    "/cuenta/mi-cuenta/",
    "/cuenta/password/",
    "/modulo/",
    "/manifest.json",
    "/sw.js",
    "/health/",
    "/static/",
)


def modulo_de_ruta(path: str) -> str | None:
    if path.startswith(PREFIJO_INTELIGENCIA):
        return MODULO_INTELIGENCIA
    if path.startswith(EXEMPT_PATH_PREFIXES):
        return None
    return MODULO_SIGA


class ModuloMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated:
            modulo = modulo_de_ruta(request.path)
            if modulo == MODULO_INTELIGENCIA:
                if not user.tiene_inteligencia:
                    raise PermissionDenied
                request.session[SESSION_KEY_MODULO] = MODULO_INTELIGENCIA
            elif modulo == MODULO_SIGA:
                if not user.tiene_siga:
                    # The PWA start_url is "/": send Inteligencia-only users home
                    # instead of a 403 page. Every other SIGA path is a 403.
                    if (
                        request.path == "/"
                        and request.method == "GET"
                        and user.tiene_inteligencia
                    ):
                        return redirect("inteligencia:paso_list")
                    raise PermissionDenied
                request.session[SESSION_KEY_MODULO] = MODULO_SIGA
        return self.get_response(request)


def modulo_activo(request) -> str:
    """Which module's chrome (header, nav) to render for this request."""
    user = request.user
    modulo = modulo_de_ruta(request.path)
    if modulo:
        return modulo
    if user.is_authenticated:
        if not user.tiene_siga:
            return MODULO_INTELIGENCIA
        if not user.tiene_inteligencia:
            return MODULO_SIGA
        return request.session.get(SESSION_KEY_MODULO, MODULO_SIGA)
    return MODULO_SIGA
