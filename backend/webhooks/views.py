"""Webhook HTTP endpoints for WhatsApp Business and Gmail."""
import json

from django.conf import settings
from django.http import HttpResponse
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .intake import ingest_gmail_payload, ingest_whatsapp_payload
from .validators import verify_gmail_webhook_secret, verify_whatsapp_signature


class WhatsAppWebhookView(APIView):
    """Meta WhatsApp Business webhook verification (GET) and event intake (POST)."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        mode = request.query_params.get("hub.mode")
        token = request.query_params.get("hub.verify_token")
        challenge = request.query_params.get("hub.challenge", "")

        if mode == "subscribe" and settings.WHATSAPP_VERIFY_TOKEN and token == settings.WHATSAPP_VERIFY_TOKEN:
            return HttpResponse(challenge, content_type="text/plain", status=status.HTTP_200_OK)
        return Response({"detail": "Webhook verification failed."}, status=status.HTTP_403_FORBIDDEN)

    def post(self, request):
        signature = request.META.get("HTTP_X_HUB_SIGNATURE_256", "")
        if not verify_whatsapp_signature(request.body, signature, settings.WHATSAPP_APP_SECRET):
            return Response({"detail": "Invalid webhook signature."}, status=status.HTTP_403_FORBIDDEN)

        try:
            payload = request.data if isinstance(request.data, dict) else json.loads(request.body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return Response({"detail": "Invalid JSON payload."}, status=status.HTTP_400_BAD_REQUEST)

        result = ingest_whatsapp_payload(payload)
        return Response(result, status=status.HTTP_200_OK)


class GmailWebhookView(APIView):
    """Gmail inbound event intake webhook (POST)."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        header_secret = request.META.get("HTTP_X_GMAIL_WEBHOOK_SECRET", "")
        if not verify_gmail_webhook_secret(header_secret, settings.GMAIL_WEBHOOK_SECRET):
            return Response({"detail": "Invalid Gmail webhook secret."}, status=status.HTTP_403_FORBIDDEN)

        if not isinstance(request.data, dict):
            return Response({"detail": "Invalid JSON payload."}, status=status.HTTP_400_BAD_REQUEST)

        result = ingest_gmail_payload(request.data)
        return Response(result, status=status.HTTP_200_OK)
