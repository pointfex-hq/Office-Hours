"""Serializers for inbound messages, decisions, and audit logs."""
from rest_framework import serializers

from .models import AuditLog, InboundMessage, MessageDecision, ReplyChoice


class MessageDecisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageDecision
        fields = [
            "id",
            "reservation_state",
            "dispatch_mode",
            "selected_option",
            "final_body",
            "provider_response_id",
            "reserved_at",
            "dispatched_at",
        ]


class InboundMessageSerializer(serializers.ModelSerializer):
    decision = MessageDecisionSerializer(read_only=True)
    external_thread_id = serializers.CharField(source="thread.external_thread_id", read_only=True)
    whatsapp_window_open = serializers.SerializerMethodField()

    class Meta:
        model = InboundMessage
        fields = [
            "id",
            "channel",
            "provider_message_id",
            "external_thread_id",
            "sender_identifier",
            "recipient_identifier",
            "subject",
            "body_text",
            "is_suppressed",
            "suppression_reason",
            "whatsapp_window_open",
            "received_at",
            "decision",
        ]

    def get_whatsapp_window_open(self, obj) -> bool:
        return obj.thread.is_whatsapp_window_open()


class ApproveDispatchSerializer(serializers.Serializer):
    selected_option = serializers.ChoiceField(choices=ReplyChoice.choices)
    final_body = serializers.CharField(min_length=1)
    modified_variables = serializers.JSONField(required=False, default=dict)


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            "id",
            "inbound_message",
            "action",
            "selected_option",
            "modified_variables",
            "provider_response_id",
            "dispatch_state",
            "details",
            "created_at",
        ]
