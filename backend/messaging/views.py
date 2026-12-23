"""Messaging API views for listing messages, approving dispatches, and reading audit logs."""
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AuditLog, DispatchMode, InboundMessage
from .serializers import (
    ApproveDispatchSerializer,
    AuditLogSerializer,
    InboundMessageSerializer,
    MessageDecisionSerializer,
)
from .services import (
    AlreadyReservedError,
    SuppressedMessageError,
    WhatsAppWindowExpiredError,
    reserve_and_record_dispatch,
)


class InboundMessageListView(APIView):
    """List inbound messages for the authenticated user."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        queryset = (
            InboundMessage.objects.select_related("thread", "decision")
            .filter(user=request.user)
            .order_by("-received_at")
        )
        channel = request.query_params.get("channel")
        if channel:
            queryset = queryset.filter(channel=channel)
        return Response(InboundMessageSerializer(queryset, many=True).data, status=status.HTTP_200_OK)


class ApproveDispatchView(APIView):
    """Approve and atomically reserve/dispatch a reply for an inbound message."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, message_id):
        inbound_message = get_object_or_404(InboundMessage, id=message_id, user=request.user)
        serializer = ApproveDispatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            decision = reserve_and_record_dispatch(
                inbound_message=inbound_message,
                user=request.user,
                selected_option=serializer.validated_data["selected_option"],
                final_body=serializer.validated_data["final_body"],
                dispatch_mode=DispatchMode.MANUAL,
                modified_variables=serializer.validated_data.get("modified_variables", {}),
            )
        except AlreadyReservedError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        except WhatsAppWindowExpiredError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except SuppressedMessageError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(MessageDecisionSerializer(decision).data, status=status.HTTP_200_OK)


class AuditLogListView(APIView):
    """Read immutable audit logs for the authenticated user."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        logs = AuditLog.objects.filter(user=request.user).order_by("-created_at")[:100]
        return Response(AuditLogSerializer(logs, many=True).data, status=status.HTTP_200_OK)
