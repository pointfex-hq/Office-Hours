"""URL routes for AI drafting APIs."""
from django.urls import path

from ai import views

app_name = "ai"

urlpatterns = [
    path("api/inbox/<int:inbound_id>/generate", views.generate, name="generate"),
    path("api/inbox/<int:inbound_id>/rephrase", views.rephrase, name="rephrase"),
    path("api/inbox/<int:inbound_id>/select", views.select, name="select"),
    path("api/inbox/<int:inbound_id>/bundle", views.bundle_state, name="bundle"),
]
