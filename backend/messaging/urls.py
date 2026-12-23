"""URL routes for messaging app."""
from django.urls import path

from .views import ApproveDispatchView, AuditLogListView, InboundMessageListView

urlpatterns = [
    path("messages", InboundMessageListView.as_view(), name="messaging-list"),
    path("messages/<uuid:message_id>/approve", ApproveDispatchView.as_view(), name="messaging-approve"),
    path("audit-logs", AuditLogListView.as_view(), name="messaging-audit-logs"),
]
