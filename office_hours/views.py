import secrets
from types import SimpleNamespace
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from messaging.adapters import N8nAdapter, RecordingAdapter
from messaging.models import AuditEvent, ChannelAccount, InboundMessage, KnowledgeState, OutboundReservation
from messaging.services import approvals, delegation, dispatch, intake, whatsapp

from .knowledge import active, render_draft
from .models import Section

DEMO_REF = "local-demo"


def card(inbound, sections):
    draft = inbound.drafts.first()
    decision = inbound.audit_events.filter(action="portal.route").first()
    reservation = getattr(inbound, "reservation", None)
    action = inbound.review_actions.first()
    reason = decision.detail if decision else "Awaiting instructor"
    if reason == "suppressed":
        return None
    status = "review" if draft else "held"
    if action and action.action in ("dismiss", "takeover"):
        status = action.get_action_display().lower()
    elif reservation and reservation.delivery in ("accepted", "delivered", "unknown", "failed"):
        status = reservation.delivery
        if inbound.account.credential_ref == DEMO_REF:
            status += " (simulated)"
    elif draft and action and action.action == "approve" and action.active:
        status = "queued"
    if reservation and reservation.hold_reason:
        reason = reservation.hold_reason
    source = sections.get(draft.evidence_ids[0]) if draft and draft.evidence_ids else None
    return SimpleNamespace(
        pk=inbound.pk, channel=inbound, channel_id=inbound.account_id, sender=inbound.sender.sender_ref,
        received=inbound.received_at, body=inbound.text, status=status, reason=reason.replace("_", " "),
        evidence=source, evidence_id=source.pk if source else None, revision=draft.revision if draft else 0,
        edited=bool(draft and draft.revision > 1), draft=draft.body if draft else "",
        simulated=inbound.account.credential_ref == DEMO_REF,
    )


@login_required
@never_cache
def inbox(request):
    channels = list(request.user.channel_accounts.prefetch_related("allowlist").order_by("channel"))
    for account in channels:
        account.allowed_senders = [entry.value for entry in account.allowlist.all() if entry.kind == "sender"]
        account.topics = [entry.value for entry in account.allowlist.all() if entry.kind == "topic"]
    sections = request.user.section_set.in_bulk()
    sources = sorted(sections.values(), key=lambda source: source.pk, reverse=True)[:30]
    style = active(request.user, "style")
    for source in sources:
        source.email = render_draft("gmail", source, style)
    messages = InboundMessage.objects.filter(account__owner=request.user).select_related(
        "account", "sender", "reservation"
    ).prefetch_related("drafts", "review_actions").order_by("-created_at")[:100]
    items = [item for inbound in messages if (item := card(inbound, sections))]
    return render(request, "inbox.html", {
        "items": items, "channels": channels, "sources": sources,
        "pending": sum(item.status == "review" for item in items),
        "held": sum(item.status == "held" for item in items),
        "has_practice_channels": any(c.connected and c.credential_ref == DEMO_REF for c in channels),
        "events": AuditEvent.objects.filter(inbound__account__owner=request.user).order_by("-pk")[:12],
        "error": request.session.pop("error", ""),
    })


def source_action(owner, form, action):
    if action == "save":
        topic, body, title = form["topic"], form["body"].strip(), form["title"].strip()
        if topic not in ("format", "deadline", "style") or not body or len(body) > 1200 or not title:
            raise ValueError("Check the section title, topic and body.")
        if topic == "style" and (body.count("|") != 1 or not all(part.strip() for part in body.split("|"))):
            raise ValueError("Use greeting|sign-off for style.")
        owner.section_set.create(topic=topic, title=title[:100], body=body)
        return
    list(owner.channel_accounts.select_for_update().order_by("pk"))
    section = get_object_or_404(owner.section_set.select_for_update(), pk=form["source"])
    if action == "publish" and section.state == "draft":
        owner.section_set.filter(topic=section.topic, state="published").update(state="superseded")
        section.state = "published"
    elif action == "retire" and section.state == "published":
        section.state = "retired"
    else:
        raise ValueError("Refresh and check the section state.")
    section.save(update_fields=["state"])
    KnowledgeState.objects.update_or_create(owner=owner, defaults={"current_version": secrets.token_hex(16)})


def simulate_intake(account, sender, body, *, message_id=None):
    if account.credential_ref != DEMO_REF:
        raise Http404
    if not sender or len(sender) > 60 or not body or len(body) > 8000:
        raise ValueError("Enter a fictional sender and a question.")
    stamp = timezone.now()
    message_id = message_id or secrets.token_hex(12)
    if account.channel == "whatsapp":
        payload = {"entry": [{"changes": [{"field": "messages", "value": {
            "metadata": {"phone_number_id": account.account_ref},
            "messages": [{"from": sender, "id": message_id, "timestamp": str(int(stamp.timestamp())),
                          "type": "text", "text": {"body": body}}],
        }}]}]}
        return whatsapp.process_whatsapp_webhook(payload, account=account)
    return intake.persist_inbound({
        "channel": account.channel, "account_id": account.account_ref, "conversation_id": sender,
        "provider_message_id": message_id, "sender_id": sender, "recipient_ids": [account.account_ref],
        "received_at": stamp.isoformat(), "text": body, "flags": [],
    }, account=account)


def channel_action(account, form, action, owner):
    if action == "simulate":
        simulate_intake(account, form["sender"].strip(), form["body"].strip())
        return
    if int(form["version"]) != account.policy_version:
        raise ValueError("Channel settings have changed. Refresh first.")
    if action == "pause":
        (delegation.resume_channel if account.paused else delegation.pause_channel)(account, owner)
    elif action == "disconnect":
        delegation.disconnect_channel(account, owner)
    elif action == "policy":
        contacts = list(dict.fromkeys(x.strip() for x in form["contacts"].split(",") if x.strip()))
        if len(contacts) > 100 or any(len(contact) > 190 for contact in contacts):
            raise ValueError("Check the number and length of allowed sender IDs.")
        delegation.set_allowlist(account, "sender", contacts, owner)
        delegation.set_allowlist(account, "topic", [topic for topic in ("format", "deadline") if topic in form], owner)
    else:
        raise ValueError("Unknown channel action.")


def demo_adapter():
    endpoint = urlsplit(settings.OFFICE_HOURS_DEMO_DISPATCH_URL)
    if endpoint.scheme == "http" and endpoint.netloc.startswith("127.0.0.1:") and endpoint.hostname == "127.0.0.1":
        return N8nAdapter(base_url=settings.OFFICE_HOURS_DEMO_DISPATCH_URL, token="")
    return RecordingAdapter(provider_id="sim-" + secrets.token_hex(12))


def review_action(account, form, action, owner):
    inbound = get_object_or_404(account.inbound_messages.select_for_update(), pk=form["item"])
    draft = inbound.drafts.first()
    revision = int(form["revision"])
    if revision != (draft.revision if draft else 0):
        raise ValueError("This item changed. Refresh and review it again.")
    if action in ("dismiss", "takeover"):
        (approvals.dismiss if action == "dismiss" else approvals.takeover)(inbound, actor=owner)
        return None
    if not draft:
        raise ValueError("This item has no supported draft.")
    if action == "edit":
        body = form["draft"].strip().replace("\r\n", "\n")
        if not body or len(body) > 4000:
            raise ValueError("Enter a draft of 1 to 4000 characters.")
        approvals.save_draft(inbound, body=body, evidence_ids=draft.evidence_ids,
                             evidence_version=draft.evidence_version, actor=owner)
        return None
    if form.get("draft", draft.body).replace("\r\n", "\n") != draft.body:
        raise ValueError("Save your edits before approval.")
    if action == "approve":
        approvals.approve(inbound, revision, actor=owner)
        return None
    if action != "simulate_dispatch" or account.credential_ref != DEMO_REF:
        raise Http404
    approval = approvals.active_approval(inbound, revision)
    if not approval:
        raise ValueError("Approve the current revision first.")
    reservation = getattr(inbound, "reservation", None)
    if reservation is None:
        reservation = dispatch.reserve(inbound, revision=revision, path=OutboundReservation.Path.MANUAL,
                                       actor=owner, approval=approval)
    elif reservation.revision != revision or reservation.approval_id != approval.pk:
        reservation = dispatch.rebind(reservation, revision=revision, actor=owner, approval=approval)
    return reservation


@login_required
@require_POST
def change(request):
    form, owner = request.POST, request.user
    action = form.get("action")
    try:
        with transaction.atomic():
            reservation = None
            if action in ("save", "publish", "retire"):
                source_action(owner, form, action)
            else:
                account = get_object_or_404(owner.channel_accounts.select_for_update(), pk=form["channel"])
                if "item" in form:
                    reservation = review_action(account, form, action, owner)
                else:
                    channel_action(account, form, action, owner)
        if reservation:
            dispatch.submit(reservation, adapter=demo_adapter())
    except (ValueError, KeyError, approvals.ReviewError, dispatch.DispatchError, intake.IntakeError,
            whatsapp.WebhookPayloadError) as error:
        request.session["error"] = str(error) if not isinstance(error, KeyError) else "Incomplete form."
    return redirect("inbox")
