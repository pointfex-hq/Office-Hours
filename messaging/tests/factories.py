"""Synthetic fixtures for the messaging platform.

All identifiers are fictional opaque references. No provider credentials,
contact lists or private correspondence appear in tests.
"""
from django.contrib.auth import get_user_model
from django.utils import timezone

from messaging.models import Channel, KnowledgeState, ReplyDraft
from messaging.services import approvals, delegation
from messaging.services.intake import persist_inbound

User = get_user_model()

RAW_TOKEN = "local-integration-token"


def make_owner(username="instructor"):
    return User.objects.create_user(username=username, password="unused-local-only")


def make_account(owner, channel=Channel.GMAIL, account_ref="demo-mail", token=RAW_TOKEN):
    return delegation.register_channel(
        owner, channel, account_ref, credential_ref="vault-ref", raw_token=token
    )


def publish_knowledge(owner, version="v1"):
    state, _ = KnowledgeState.objects.get_or_create(owner=owner)
    state.current_version = version
    state.save(update_fields=["current_version", "updated_at"])
    return state


def message_payload(account, **overrides):
    payload = {
        "channel": account.channel,
        "account_id": account.account_ref,
        "conversation_id": "thread-1",
        "provider_message_id": "mail-1",
        "sender_id": "student-1",
        "recipient_ids": [account.account_ref],
        "received_at": "2026-12-21T04:00:00Z",
        "text": "What file type should I submit?",
        "flags": [],
    }
    if account.channel == Channel.WHATSAPP:
        payload["received_at"] = (timezone.now() - timezone.timedelta(minutes=1)).isoformat()
    payload.update(overrides)
    return payload


def make_inbound(account, **overrides):
    inbound, _created = persist_inbound(message_payload(account, **overrides), account=account)
    return inbound


def make_draft(inbound, *, body="Please submit a PDF.", evidence_ids=None,
               evidence_version="v1", actor=None):
    return approvals.save_draft(
        inbound,
        body=body,
        evidence_ids=evidence_ids if evidence_ids is not None else ["format-v2"],
        evidence_version=evidence_version,
        actor=actor,
    )


def approve_latest(inbound, actor):
    draft = ReplyDraft.latest(inbound)
    return approvals.approve(inbound, draft.revision, actor=actor)


def hours_from_now(hours):
    return timezone.now() + timezone.timedelta(hours=hours)
