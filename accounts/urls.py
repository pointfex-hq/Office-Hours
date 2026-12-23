"""URL routes for accounts and JWT session management."""
from django.urls import path

from accounts import views

app_name = "accounts"

urlpatterns = [
    path("api/auth/register", views.register, name="register"),
    path("api/auth/login", views.login, name="login"),
    path("api/auth/refresh", views.refresh, name="refresh"),
    path("api/auth/me", views.me, name="me"),
]
