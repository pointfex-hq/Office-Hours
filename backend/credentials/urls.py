"""URL routes for credentials app."""
from django.urls import path

from .views import CredentialStatusView, GmailCredentialView, WhatsAppCredentialView

urlpatterns = [
    path("", CredentialStatusView.as_view(), name="credentials-status"),
    path("whatsapp", WhatsAppCredentialView.as_view(), name="credentials-whatsapp"),
    path("gmail", GmailCredentialView.as_view(), name="credentials-gmail"),
]
