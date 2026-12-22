"""URL configuration for the single-service instructor portal."""
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@require_safe
@never_cache
def readiness(request):
    try:
        with connection.cursor() as probe:
            probe.execute("SELECT 1")
            ready = probe.fetchone() == (1,)
    except DatabaseError:
        ready = False
    if ready:
        return JsonResponse({"status": "ready"})
    return JsonResponse({"status": "unavailable"}, status=503)


urlpatterns = [
    path("health", readiness, name="readiness"),
    path("", include("messaging.urls")),
]
