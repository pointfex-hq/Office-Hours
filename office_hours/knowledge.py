import re

from messaging.models import AuditEvent, KnowledgeState
from messaging.services.approvals import save_draft

from .models import Section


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
    greeting, signoff = (style.body if style else "Hello,|Best regards,").split("|", 1)
    return f"{greeting}\n\n{source.body}\n\n{signoff}"



def prepare_draft(inbound):
    """Record one decision at intake for accounts with published course content."""
    account = inbound.account
    knowledge = KnowledgeState.objects.filter(owner=account.owner).first()
    if not knowledge:
        return
    reason = classify(inbound.text)
    flags = inbound.flags
    if any(flag in flags for flag in ("bounce", "self", "mailing_list", "automated")):
        reason = "suppressed"
    elif flags or inbound.recipient_refs != [account.account_ref]:
        reason = "manual_handling"
    elif account.paused:
        reason = "paused"
    elif inbound.conversation.manual_response_at:
        reason = "human_request"
    elif not account.allowlist.filter(kind="sender", value=inbound.sender.sender_ref).exists():
        reason = "unknown_sender"
    elif reason in ("format", "deadline"):
        topic = reason
        reason = "topic_disabled"
        if account.allowlist.filter(kind="topic", value=topic).exists():
            from django.db import connection

            sections = Section.objects.filter(
                owner=account.owner, topic=topic, state="published"
            )
            if connection.vendor == "postgresql":
                from django.contrib.postgres.search import SearchVector

                source = sections.annotate(
                    search=SearchVector("topic", "title", "body", config="english")
                ).filter(search=topic).first()
            else:
                source = sections.first()
            reason = "no_evidence"
            if source:
                style = active(account.owner, "style")
                save_draft(inbound, body=render_draft(account.channel, source, style),
                           evidence_ids=[source.pk], evidence_version=knowledge.current_version)
                reason = "review_mode"
    AuditEvent.objects.create(inbound=inbound, action="portal.route", detail=reason)
