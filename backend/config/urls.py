"""Root URL configuration for Office Hours."""
from django.contrib import admin
from django.urls import include, path

from .views import health_check

urlpatterns = [
    path("health", health_check, name="health-check"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/packages/", include("packages.urls")),
    path("api/credentials/", include("credentials.urls")),
    path("api/messaging/", include("messaging.urls")),
    path("api/webhooks/", include("webhooks.urls")),
]
