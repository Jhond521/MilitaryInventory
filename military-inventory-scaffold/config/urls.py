from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import include, path

from apps.accounts.views import elegir_modulo


def health(_request):
    """Liveness endpoint used by the smoke test and the deploy platform."""
    return JsonResponse({"status": "ok"})


def pwa_manifest(_request):
    """Web app manifest (RF-17), served from a stable root URL — not under
    /static/, so whitenoise's hashed filenames don't break it."""
    path_ = settings.BASE_DIR / "static" / "manifest.json"
    return FileResponse(path_.open("rb"), content_type="application/manifest+json")


def pwa_service_worker(_request):
    """Service worker (RF-17). Must be served at the origin root so its
    default scope covers the whole app, not just /static/."""
    path_ = settings.BASE_DIR / "static" / "sw.js"
    response = FileResponse(path_.open("rb"), content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    return response


urlpatterns = [
    path("health/", health, name="health"),
    path("manifest.json", pwa_manifest, name="pwa-manifest"),
    path("sw.js", pwa_service_worker, name="pwa-service-worker"),
    path("cuenta/", include("apps.accounts.urls")),
    path("modulo/", elegir_modulo, name="elegir_modulo"),
    path("inteligencia/", include("apps.inteligencia.urls")),
    path("", include("apps.inventory.urls")),
]
