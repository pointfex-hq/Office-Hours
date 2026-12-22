from datetime import timedelta
import re

from django.contrib.postgres.search import SearchVector
from django.db import transaction
from django.utils import timezone

from .models import Channel, Conversation, Event, Message, Reservation, Section


def audit(item, action):
    Event.objects.create(owner_id=item.channel.owner_id, item=item.pk, action=action,
                         revision=item.revision, evidence_id=item.evidence_id)


def classify(text):
    value = text.casefold()
    for reason, pattern in [
        ("human_request", r"\b(human|person|speak|call|instructor|teacher)\b"),
        ("exception", r"\b(late|extension|extend|extra|tomorrow|delay|permission|exception|after)\b"),
        ("sensitive", r"\b(grade|grades|mark|marks|medical|ill|password|personal|appeal|dispute)\b"),
    ]:
        if re.search(pattern, value):
            return reason
    # Only explicitly supported synthetic wording may generate a draft.
    words = set(re.findall(r"\w+", value))
    allowed = set(("a an the my our team project report submission assignment i we you please can could "
                   "tell me what which is are do should use submit send file files type format pdf deadline "
                   "when date time due for it in how many need to as required by").split())
    if not words or words - allowed or re.search(r"[^a-z\s?.,!]", value):
        return "unsupported"
    topics = [name for name, keys in [("format", {"format", "type", "pdf", "files"}),
                                      ("deadline", {"deadline", "due", "date", "time", "when"})] if words & keys]
    return topics[0] if len(topics) == 1 else "ambiguous"


def active(owner, topic):
    return Section.objects.filter(owner=owner, topic=topic, state="published").first()


def render_draft(kind, source, style):
    if kind == "whatsapp":
        return source.body
    greeting, signoff = (style.body if style else "Hello team,|Best, Dr. Sen").split("|", 1)
    return f"{greeting}\n\n{source.body}\n\n{signoff}"


def eligible(item, now):
    ch = item.channel
    return (ch.connected and not ch.paused and not item.conversation.human
            and item.policy == ch.version and item.sender in ch.contacts
            and item.draft and item.evidence_id and item.evidence.state == "published"
            and item.evidence.topic in ch.topics and item.style == active(ch.owner, "style")
            and item.conversation.message_set.exclude(status="suppressed").order_by("-received", "-pk").first() == item
            and (ch.kind == "gmail" or timedelta(0) <= now - item.received < timedelta(hours=24)))


def cancel_pending(items, *, reason):
    queued = items.filter(status="queued")
    Reservation.objects.filter(message__in=queued, state="queued").update(state="cancelled")
    queued.update(status="review", reason=reason)


def reserve(item, actor):
    if not eligible(item, timezone.now()):
        raise ValueError("Review required. Check the latest message, policy, evidence and time window.")
    claim, _ = Reservation.objects.get_or_create(message=item, defaults={"revision": item.revision, "actor": actor})
    if claim.state not in ("queued", "cancelled"):
        raise ValueError("Reconcile the existing result before taking action.")
    claim.revision, claim.actor, claim.state = item.revision, actor, "queued"
    claim.save()
    item.status = "queued"
    item.save()
    audit(item, actor + "_queued")


@transaction.atomic
def ingest(channel_id, data):
    ch = Channel.objects.select_for_update().get(pk=channel_id)
    if not ch.connected:
        raise ValueError("Disconnected")
    old = Message.objects.filter(channel=ch, provider_id=data["provider_message_id"]).first()
    if old:
        return old, False
    thread, _ = Conversation.objects.get_or_create(channel=ch, external_id=data["conversation_id"])
    flags = set(data["flags"])
    topic = classify(data["text"])
    reason = topic
    if flags & {"bounce", "self", "mailing_list", "automated"}:
        reason = "suppressed"
    elif flags or data["recipient_ids"] != [ch.account]:
        reason = "manual_handling"
    elif topic == "human_request":
        thread.human = True
        thread.save(update_fields=["human"])
        cancel_pending(thread.message_set.all(), reason="human_request")
    elif ch.paused or thread.human:
        reason = "human_request" if thread.human else "paused"
    elif data["sender_id"] not in ch.contacts:
        reason = "unknown_sender"
    elif topic in ("format", "deadline"):
        reason = "no_evidence" if topic in ch.topics else "topic_disabled"
    source = style = None
    draft = ""
    if reason == "no_evidence":
        source = Section.objects.filter(owner=ch.owner, topic=topic, state="published").annotate(
            search=SearchVector("topic", "title", "body", config="english")
        ).filter(search=topic).first()
        if source:
            style = active(ch.owner, "style")
            draft = render_draft(ch.kind, source, style)
            reason = "review_mode"
    item = Message.objects.create(channel=ch, conversation=thread, provider_id=data["provider_message_id"],
        sender=data["sender_id"], received=data["received_at"], body=data["text"], policy=ch.version,
        draft=draft, reason=reason, evidence=source, style=style,
        status="review" if draft else ("suppressed" if reason == "suppressed" else "held"))
    if reason != "suppressed":
        previous = thread.message_set.exclude(pk=item.pk).filter(received__lte=item.received)
        cancel_pending(previous, reason="new_inbound")
    audit(item, reason)
    if ch.automatic and eligible(item, timezone.now()):
        reserve(item, "automatic")
    return item, True
