"""Draft generation, option selection and autopilot dispatch."""
from django.db import transaction
from django.utils import timezone

from ai.adapters import (
    AIError,
    DEFAULT_SYSTEM_PROMPT,
    DeterministicAdapter,
    get_adapter,
    substitute,
)
from ai.models import DraftBundle
from messaging.models import AuditEvent, OutboundReservation
from messaging.services import approvals, delegation, dispatch

ALWAYS_REVIEW_FLAGS = {"extension_request", "human_request", "attachment", "sensitive"}
REPHRASE_TONES = {
    "professional": "Professional, polished, and respectful",
    "friendly": "Friendly, approachable, and clear",
    "warm": "Warm, encouraging, and personal",
    "empathetic": "Empathetic, patient, and supportive",
    "concise": "Direct and concise while still courteous",
}
REPLY_LENGTHS = {
    "short": (25, 50),
    "standard": (50, 100),
    "detailed": (100, 160),
}


def rephrase_draft(inbound, *, current_draft, tone, length, adapter=None):
    """Generate a review-only rephrase with an explicit tone and size target."""
    from accounts.models import AIBehaviorConfig

    tone = str(tone or "").strip().lower()
    length = str(length or "").strip().lower()
    if tone not in REPHRASE_TONES:
        raise ValueError("Choose a supported tone")
    if length not in REPLY_LENGTHS:
        raise ValueError("Choose a supported reply length")

    adapter = adapter or get_adapter()
    if not callable(getattr(adapter, "rephrase", None)):
        raise AIError("A configured AI provider is required for rephrasing")

    behavior, _ = AIBehaviorConfig.objects.get_or_create(user=inbound.account.owner)
    evidence = evidence_snippets(inbound)
    minimum, maximum = REPLY_LENGTHS[length]
    knowledge_parts = []
    if behavior.knowledge_base_text.strip():
        knowledge_parts.append(behavior.knowledge_base_text.strip())
    knowledge_parts.extend(snippet.strip() for snippet in evidence if snippet.strip())
    knowledge = (
        "\n".join(f"- {snippet}" for snippet in knowledge_parts) or "- None provided"
    )
    prompt = (
        "Rephrase the current instructor reply for the student. Preserve its factual "
        "meaning and do not invent policies, dates, promises, or details. Use only the "
        "approved course evidence below. Return only the finished reply text, with no "
        "heading, quotation marks, or explanation.\n\n"
        f"Selected tone: {REPHRASE_TONES[tone]}.\n"
        f"Target length: {minimum}–{maximum} words.\n\n"
        f"Approved course evidence:\n{knowledge}\n\n"
        f"Student's message:\n{inbound.text}\n\n"
        f"Current reply to rephrase:\n{current_draft}"
    )
    persona = (behavior.persona or "").strip() or DEFAULT_SYSTEM_PROMPT
    rewritten = adapter.rephrase(
        prompt=prompt,
        system=persona + "\nDo not send the reply; return a draft for human review only.",
    )
    rewritten = str(rewritten or "").strip()
    if not rewritten or len(rewritten) > 10000:
        raise AIError("AI provider returned an unusable rewrite")
    return rewritten


def evidence_snippets(inbound):
    """Approved knowledge snippets for the message (lazy import).

    One-course knowledge is small, so every published section is offered to
    the generator as approved context, exactly as retrieval would provide it.
    """
    from office_hours.models import Section

    snippets = []
    for section in Section.objects.filter(
        owner=inbound.account.owner, state="published"
    ).exclude(topic="style").order_by("-created")[:5]:
        snippets.append(section.body[:400])
    return snippets


@transaction.atomic
def generate_bundle(inbound, *, adapter=None, behavior=None, force=False):
    """Produce three structured reply options for one inbound message."""
    existing = DraftBundle.objects.filter(inbound=inbound).first()
    if existing is not None and not force:
        return existing, False
    if behavior is None:
        from accounts.models import AIBehaviorConfig

        behavior, _ = AIBehaviorConfig.objects.get_or_create(user=inbound.account.owner)
    adapter = adapter or get_adapter()
    evidence = evidence_snippets(inbound)
    generator_note = ""
    try:
        result = adapter.generate(
            message=inbound.text,
            channel=inbound.account.channel,
            behavior=behavior,
            evidence=evidence,
        )
    except Exception as error:
        # A provider outage must never block the review queue: fall back to
        # the deterministic engine and record why.
        from ai.adapters import AIError, DeterministicAdapter

        if isinstance(error, AIError):
            result = DeterministicAdapter().generate(
                message=inbound.text,
                channel=inbound.account.channel,
                behavior=behavior,
                evidence=evidence,
            )
            generator_note = f" fallback=provider_error:{str(error)[:80]}"
        else:
            raise
    bundle, _created = DraftBundle.objects.update_or_create(
        inbound=inbound,
        defaults={
            "accept_text": result["accept_text"],
            "reject_text": result["reject_text"],
            "neutral_text": result["neutral_text"],
            "variables_json": result["variables"],
            "recommended_option": result["recommended_option"],
            "reason": result["reason"],
            "generator": result["generator"],
            "status": DraftBundle.Status.PENDING,
            "selected_option": "",
            "final_body": "",
        },
    )
    AuditEvent.objects.create(
        inbound=inbound,
        action="ai.generate",
        detail=f"generator={result['generator']} recommended={result['recommended_option']}{generator_note}",
    )
    return bundle, True


@transaction.atomic
def select_option(inbound, option, *, variables=None, actor=None):
    """Turn one option into the immutable draft revision the owner approves."""
    bundle = DraftBundle.objects.select_for_update().get(inbound=inbound)
    if option not in ("accept", "reject", "neutral"):
        raise ValueError("Choose accept, reject or neutral")
    template = bundle.option_text(option)
    if not template:
        raise ValueError("This option has no text")
    merged = dict(bundle.variables_json or {})
    merged.update({str(k): str(v) for k, v in (variables or {}).items()})
    body = substitute(template, merged).strip()
    if not body:
        raise ValueError("The reply is empty after variable substitution")
    draft = approvals.save_draft(
        inbound,
        body=body,
        evidence_ids=[],
        evidence_version=_knowledge_version(inbound),
        actor=actor,
    )
    bundle.selected_option = option
    bundle.modified_variables_json = merged
    bundle.final_body = body
    bundle.status = DraftBundle.Status.PENDING
    bundle.save(
        update_fields=[
            "selected_option",
            "modified_variables_json",
            "final_body",
            "status",
            "updated_at",
        ]
    )
    AuditEvent.objects.create(
        inbound=inbound,
        action="ai.select",
        revision=draft.revision,
        actor=actor,
        detail=f"option={option}",
    )
    return bundle, draft


def _knowledge_version(inbound):
    from messaging.models import KnowledgeState

    state = KnowledgeState.objects.filter(owner=inbound.account.owner).first()
    return state.current_version if state else ""


def autopilot_eligible(inbound, behavior=None):
    """Return a hold reason or None when autopilot may act (FR-04)."""
    from accounts.models import SystemSettings

    if not SystemSettings.get().autopilot_master_enabled:
        return "master_disabled"
    account = inbound.account
    if account.mode != account.Mode.AUTO_SEND:
        return "review_mode"
    if account.paused:
        return "paused"
    if not account.connected:
        return "disconnected"
    # Automated traffic is recorded but never answered: bounces, no-reply
    # senders, mailing lists, self-mail and out-of-office responses.
    if set(inbound.flags or []) & {"bounce", "self", "mailing_list", "automated"}:
        return "suppressed"
    if not delegation.sender_allowed(account, inbound.sender.sender_ref):
        return "sender_not_allowed"
    flags = set(inbound.flags or [])
    exceptions = set(behavior.effective_exceptions() if behavior else []) | ALWAYS_REVIEW_FLAGS
    if flags & exceptions:
        return "always_review_exception"
    if account.channel == "whatsapp":
        window = inbound.conversation.service_window_expires_at
        if window is not None and window <= timezone.now():
            return "outside_service_window"
    return None


def try_autopilot(inbound, *, ai_adapter=None, send_adapter=None, behavior=None):
    """Generate, select the recommended option and dispatch atomically.

    The AI chooses the reply type (accept, reject or neutral) and the send
    happens without human action. Any failure is recorded and the queued
    claim stays recoverable instead of dying silently.
    """
    if behavior is None:
        from accounts.models import AIBehaviorConfig

        behavior, _ = AIBehaviorConfig.objects.get_or_create(user=inbound.account.owner)
    reason = autopilot_eligible(inbound, behavior)
    if reason:
        AuditEvent.objects.create(inbound=inbound, action="ai.autopilot", detail=f"held={reason}")
        return {"dispatched": False, "reason": reason}
    try:
        bundle, _created = generate_bundle(inbound, adapter=ai_adapter, behavior=behavior, force=True)
        from ai.adapters import extract_variables

        variables = extract_variables(inbound.text)
        _bundle, draft = select_option(
            inbound, bundle.recommended_option, variables=variables, actor=None
        )
        approval = approvals.approve(inbound, draft.revision, actor=inbound.account.owner)
        reservation = dispatch.reserve(
            inbound,
            revision=draft.revision,
            path=OutboundReservation.Path.AUTOMATIC,
            actor=None,
            approval=approval,
        )
        reservation = dispatch.submit(
            reservation, adapter=send_adapter or adapter_for(inbound)
        )
    except dispatch.ReservationConflict:
        return resume_pending(inbound, send_adapter=send_adapter)
    except dispatch.DispatchError as error:
        AuditEvent.objects.create(
            inbound=inbound, action="ai.autopilot", detail=f"held={getattr(error, 'reason', error)}"
        )
        return {"dispatched": False, "reason": getattr(error, "reason", str(error))}
    except Exception as error:
        # Never let an unexpected failure kill the poll loop or strand work
        # without explanation: the claim stays queued for resume_pending.
        AuditEvent.objects.create(
            inbound=inbound, action="ai.autopilot", detail=f"error={type(error).__name__}: {str(error)[:120]}"
        )
        return {"dispatched": False, "reason": f"error:{type(error).__name__}"}
    bundle.status = DraftBundle.Status.SENT
    bundle.save(update_fields=["status", "updated_at"])
    return {"dispatched": True, "delivery": reservation.delivery, "reservation_id": reservation.pk}


def resume_pending(inbound, *, send_adapter=None):
    """Complete previously claimed work that never reached submission."""
    from messaging.models import OutboundReservation

    fresh = type(inbound).objects.get(pk=inbound.pk)
    try:
        reservation = fresh.reservation
    except OutboundReservation.DoesNotExist:
        return {"dispatched": False, "reason": "no_reservation"}
    if reservation.delivery not in (
        OutboundReservation.Delivery.NOT_SENT,
        OutboundReservation.Delivery.QUEUED,
    ) or reservation.submission_attempts:
        return {"dispatched": False, "reason": f"delivery={reservation.delivery}"}
    try:
        reservation = dispatch.submit(
            reservation, adapter=send_adapter or adapter_for(inbound)
        )
    except dispatch.DispatchError as error:
        AuditEvent.objects.create(
            inbound=inbound, action="ai.autopilot", detail=f"resume_held={getattr(error, 'reason', error)}"
        )
        return {"dispatched": False, "reason": getattr(error, "reason", str(error))}
    except Exception as error:
        AuditEvent.objects.create(
            inbound=inbound, action="ai.autopilot", detail=f"resume_error={type(error).__name__}: {str(error)[:120]}"
        )
        return {"dispatched": False, "reason": f"error:{type(error).__name__}"}
    bundle = getattr(inbound, "draft_bundle", None)
    if bundle is not None and bundle.status != DraftBundle.Status.SENT:
        bundle.status = DraftBundle.Status.SENT
        bundle.save(update_fields=["status", "updated_at"])
    return {"dispatched": True, "delivery": reservation.delivery, "reservation_id": reservation.pk}


def adapter_for(inbound):
    """Build the outbound channel adapter, honoring DRY_RUN."""
    from messaging.providers import build_adapter

    return build_adapter(inbound.account)


def on_inbound(inbound, *, ai_adapter=None, send_adapter=None):
    """Standard post-ingestion hook: draft three options, then autopilot.

    Every qualified inbound message receives a structured draft bundle. When
    the channel is in autopilot mode and safety rules pass, the AI picks the
    reply type and it is reserved and dispatched atomically. Previously
    claimed work that never reached submission is resumed instead of being
    duplicated.
    """
    from messaging.models import OutboundReservation

    fresh = type(inbound).objects.get(pk=inbound.pk)
    try:
        existing = fresh.reservation
    except OutboundReservation.DoesNotExist:
        existing = None
    if existing is not None and existing.submission_attempts == 0 and existing.delivery in (
        "not_sent",
        "queued",
    ):
        result = resume_pending(inbound, send_adapter=send_adapter)
        return {"bundle_id": existing.pk, "created": False, "autopilot": result}
    bundle, created = generate_bundle(inbound, adapter=ai_adapter)
    result = {"bundle_id": bundle.pk, "created": created, "autopilot": None}
    if inbound.account.mode == inbound.account.Mode.AUTO_SEND:
        result["autopilot"] = try_autopilot(
            inbound, ai_adapter=ai_adapter, send_adapter=send_adapter
        )
    return result


def resolve_deterministic():
    return DeterministicAdapter()
