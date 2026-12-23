"""Per-channel delegation settings (E1, FR-04).

New channels start in review mode with empty allowlists. Pausing or
disconnecting one channel leaves the other channels available. Every
mutation bumps ``policy_version`` so queued work can detect policy changes.
"""
from django.db import transaction
from django.utils import timezone

from messaging.models import AllowlistEntry, AuditEvent, ChannelAccount


class DelegationError(Exception):
    code = "delegation_error"


def register_channel(
    owner,
    channel,
    account_ref,
    *,
    credential_ref="",
    raw_token=None,
):
    """Register a channel connection with review defaults and no allowlist."""
    if ChannelAccount.objects.filter(channel=channel, account_ref=account_ref).exists():
        raise DelegationError("Channel account already registered")
    account = ChannelAccount(
        owner=owner,
        channel=channel,
        account_ref=account_ref,
        credential_ref=credential_ref,
        mode=ChannelAccount.Mode.REVIEW,
        paused=False,
        connected=True,
        policy_version=1,
    )
    account.set_integration_token(raw_token or ChannelAccount.issue_integration_token())
    account.save()
    AuditEvent.objects.create(
        actor=owner,
        action="channel.register",
        policy_version=account.policy_version,
        detail=f"{account.channel}:{account.account_ref} review/no-allowlist",
    )
    return account


def _bump(account, actor, action, detail=""):
    account.policy_version += 1
    account.save(update_fields=["policy_version", "updated_at"])
    AuditEvent.objects.create(
        actor=actor,
        action=action,
        policy_version=account.policy_version,
        detail=detail or f"{account.channel}:{account.account_ref}",
    )


@transaction.atomic
def set_mode(account, mode, actor):
    if mode not in ChannelAccount.Mode.values:
        raise DelegationError("Unknown mode")
    account.mode = mode
    account.save(update_fields=["mode", "updated_at"])
    _bump(account, actor, "channel.mode", f"{account.channel}:{account.account_ref} {mode}")


@transaction.atomic
def set_allowlist(account, kind, values, actor):
    """Replace one allowlist section. New channels keep empty allowlists."""
    if kind not in AllowlistEntry.Kind.values:
        raise DelegationError("Unknown allowlist kind")
    account.allowlist.filter(kind=kind).delete()
    for value in values:
        AllowlistEntry.objects.create(account=account, kind=kind, value=str(value))
    _bump(
        account,
        actor,
        "channel.allowlist",
        f"{account.channel}:{account.account_ref} {kind}={len(values)}",
    )


@transaction.atomic
def pause_channel(account, actor):
    account.paused = True
    account.save(update_fields=["paused", "updated_at"])
    _bump(account, actor, "channel.pause")


@transaction.atomic
def resume_channel(account, actor):
    account.paused = False
    account.save(update_fields=["paused", "updated_at"])
    _bump(account, actor, "channel.resume")


@transaction.atomic
def disconnect_channel(account, actor):
    """Disconnecting suspends intake and dispatch on this account only."""
    account.connected = False
    account.save(update_fields=["connected", "updated_at"])
    _bump(account, actor, "channel.disconnect")


@transaction.atomic
def reconnect_channel(account, actor):
    account.connected = True
    account.save(update_fields=["connected", "updated_at"])
    _bump(account, actor, "channel.reconnect")


def dispatch_blockers(account):
    """Return channel-eligibility blockers for dispatch, in check order."""
    if not account.connected:
        return "disconnected"
    if account.paused:
        return "paused"
    return None


def sender_allowed(account, sender_ref):
    if account.mode != ChannelAccount.Mode.AUTO_SEND:
        return False
    if account.allowlist.filter(kind="sender", value="*").exists():
        return True
    return account.allowlist.filter(kind="sender", value=sender_ref).exists()


def topic_allowed(account, topic):
    if account.allowlist.filter(kind="topic", value="*").exists():
        return True
    return account.allowlist.filter(kind="topic", value=topic).exists()
