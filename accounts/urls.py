"""URL routes for accounts, JWT sessions, pending page and admin CMS."""
from django.urls import path

from accounts import views

app_name = "accounts"

urlpatterns = [
    path("pending", views.pending_page, name="pending"),
    path("cms", views.cms_page, name="cms"),
    path("api/auth/register", views.register, name="register"),
    path("api/auth/login", views.login, name="login"),
    path("api/auth/refresh", views.refresh, name="refresh"),
    path("api/auth/me", views.me, name="me"),
    path("api/cms/users", views.cms_users, name="cms-users"),
    path("api/cms/users/<int:user_id>/approve", views.cms_approve, name="cms-approve"),
    path("api/cms/users/<int:user_id>/revoke", views.cms_revoke, name="cms-revoke"),
    path("api/cms/autopilot-master", views.cms_autopilot_master, name="cms-autopilot-master"),
    path("api/cms/autopilot-master/toggle", views.cms_autopilot_master_toggle, name="cms-autopilot-master-toggle"),
]
