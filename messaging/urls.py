"""URL routes for the messaging platform."""
from django.urls import path

from messaging import views

app_name = "messaging"

urlpatterns = [
    path("api/intake/inbound", views.intake_inbound, name="intake-inbound"),
    path(
        "api/webhooks/whatsapp/<str:account_ref>",
        views.whatsapp_webhook,
        name="whatsapp-webhook",
    ),
    path("api/review/<int:inbound_id>/drafts", views.review_draft, name="review-draft"),
    path("api/review/<int:inbound_id>/approve", views.review_approve, name="review-approve"),
    path("api/review/<int:inbound_id>/dismiss", views.review_dismiss, name="review-dismiss"),
    path("api/review/<int:inbound_id>/takeover", views.review_takeover, name="review-takeover"),
    path("api/dispatch/<int:inbound_id>", views.dispatch_now, name="dispatch-now"),
    path(
        "api/dispatch/reconcile/<int:reservation_id>",
        views.dispatch_reconcile,
        name="dispatch-reconcile",
    ),
]
