"""Views for submitting encrypted credentials and viewing connection health."""
from django.db import transaction
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AutomationScriptConfig, GmailCredential, WhatsAppCredential
from .serializers import (
    GmailCredentialInputSerializer,
    WhatsAppCredentialInputSerializer,
    generate_automation_script_payload,
)


class CredentialStatusView(APIView):
    """Return masked connection status and auto-generated script config for the user."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        wa = WhatsAppCredential.objects.filter(user=request.user).first()
        gm = GmailCredential.objects.filter(user=request.user).first()
        script = AutomationScriptConfig.objects.filter(user=request.user).first()
        return Response(
            {
                "whatsapp": {
                    "connected": wa is not None,
                    "phone_number_id": wa.phone_number_id if wa else None,
                    "health_status": wa.health_status if wa else None,
                    "autopilot_enabled": wa.autopilot_enabled if wa else False,
                },
                "gmail": {
                    "connected": gm is not None,
                    "email_address": gm.email_address if gm else None,
                    "health_status": gm.health_status if gm else None,
                    "autopilot_enabled": gm.autopilot_enabled if gm else False,
                },
                "automation_script": script.config_payload if script else None,
            },
            status=status.HTTP_200_OK,
        )


class WhatsAppCredentialView(APIView):
    """Submit or update encrypted WhatsApp Business API credentials."""

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = WhatsAppCredentialInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cred = serializer.save_for_user(request.user)

        script_payload = generate_automation_script_payload(request.user)
        script, _ = AutomationScriptConfig.objects.update_or_create(
            user=request.user,
            defaults={"config_payload": script_payload, "is_active": True},
        )
        return Response(
            {
                "channel": "whatsapp",
                "phone_number_id": cred.phone_number_id,
                "health_status": cred.health_status,
                "automation_script": script.config_payload,
            },
            status=status.HTTP_201_CREATED,
        )


class GmailCredentialView(APIView):
    """Submit or update encrypted Gmail OAuth credentials."""

    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = GmailCredentialInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cred = serializer.save_for_user(request.user)

        script_payload = generate_automation_script_payload(request.user)
        script, _ = AutomationScriptConfig.objects.update_or_create(
            user=request.user,
            defaults={"config_payload": script_payload, "is_active": True},
        )
        return Response(
            {
                "channel": "gmail",
                "email_address": cred.email_address,
                "health_status": cred.health_status,
                "automation_script": script.config_payload,
            },
            status=status.HTTP_201_CREATED,
        )
