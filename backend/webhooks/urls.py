"""URL routes for webhooks app."""
from django.urls import path

from .views import GmailWebhookView, WhatsAppWebhookView

urlpatterns = [
    path("whatsapp", WhatsAppWebhookView.as_view(), name="webhook-whatsapp"),
    path("gmail", GmailWebhookView.as_view(), name="webhook-gmail"),
]
