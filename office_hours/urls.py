"""URL configuration for the single-service instructor portal."""
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from office_hours import api
from office_hours import views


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
    # Pages
    path("", views.landing, name="landing"),
    path("login", views.login_page, name="login"),
    path("register", views.register_page, name="register"),
    path("packages", views.packages_page, name="packages"),
    path("onboarding", views.onboarding_page, name="onboarding"),
    path("dashboard", views.dashboard, name="dashboard"),
    path("dashboard/inbox", views.inbox_page, name="dashboard-inbox"),
    path("dashboard/settings", views.settings_page, name="dashboard-settings"),
    path("dashboard/history", views.history_page, name="dashboard-history"),
    # Portal APIs
    path("api/connections", api.connections, name="api-connections"),
    path("api/connections/create", api.connection_create, name="api-connection-create"),
    path("api/connections/<int:account_id>/test", api.connection_test, name="api-connection-test"),
    path("api/connections/<int:account_id>/mode", api.connection_mode, name="api-connection-mode"),
    path("api/connections/<int:account_id>/pause", api.connection_pause, name="api-connection-pause"),
    path(
        "api/connections/<int:account_id>/poll-interval",
        api.connection_poll_interval,
        name="api-connection-poll-interval",
    ),
    path(
        "api/connections/<int:account_id>/disconnect",
        api.connection_disconnect,
        name="api-connection-disconnect",
    ),
    path(
        "api/connections/<int:account_id>/automation-script",
        api.connection_script,
        name="api-connection-script",
    ),
    path("api/ai-behavior", api.ai_behavior, name="api-ai-behavior"),
    path("api/ai-behavior/save", api.ai_behavior_save, name="api-ai-behavior-save"),
    path("api/inbox", api.inbox_feed, name="api-inbox"),
    path("api/inbox/scan", api.scan_now, name="api-inbox-scan"),
    path("api/history", api.history_feed, name="api-history"),
    path("api/audit", api.audit_feed, name="api-audit"),
    path("api/sections", views.section_list, name="api-sections"),
    path("api/sections/save", views.section_save, name="api-section-save"),
    path(
        "api/sections/<int:section_id>/transition",
        views.section_transition,
        name="api-section-transition",
    ),
    path("api/inbox/simulate", views.simulate_event, name="api-inbox-simulate"),
    # Account, package, AI and messaging APIs
    path("", include("accounts.urls")),
    path("", include("packages.urls")),
    path("", include("ai.urls")),
    path("", include("messaging.urls")),
]
