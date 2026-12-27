"""Portal pages and knowledge APIs for the owner interface.

Pages are server-rendered Django templates hydrated by ``static/js/app.js``,
which calls the JSON APIs with the JWT session. All dashboard pages are
protected and redirect anonymous visitors to /login.
"""
import secrets

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from ai.drafting import on_inbound
from messaging.models import AuditEvent, Channel, ChannelAccount, InboundMessage
from messaging.services import intake, whatsapp

from accounts.middleware import user_approved
from .models import Section


def _json_body(request):
    import json

    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except ValueError:
        return None


def approved_page(view):
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if not user_approved(request.user):
            return redirect("pending")
        return view(request, *args, **kwargs)

    wrapped.__name__ = view.__name__
    return wrapped


# --------------------------------------------------------------------------- pages


@never_cache
@require_safe
def landing(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "landing.html")


@never_cache
@require_safe
def login_page(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "login.html")


@never_cache
@require_safe
def register_page(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "register.html")


@login_required
@require_safe
@approved_page
def packages_page(request):
    return render(request, "packages.html")


@login_required
@require_safe
@approved_page
def onboarding_page(request):
    return render(request, "onboarding.html")


@login_required
@never_cache
@require_safe
@approved_page
def dashboard(request):
    return render(request, "dashboard.html")


@login_required
@never_cache
@require_safe
@approved_page
def inbox_page(request):
    return render(request, "inbox.html")


@login_required
@never_cache
@require_safe
@approved_page
def settings_page(request):
    return render(request, "settings.html")


@login_required
@never_cache
@require_safe
@approved_page
def history_page(request):
    return render(request, "history.html")


# ------------------------------------------------------------------- knowledge API


@login_required
@require_safe
def section_list(request):
    sections = list(request.user.section_set.order_by("-created")[:50])
    return JsonResponse(
        {
            "sections": [
                {
                    "id": section.pk,
                    "topic": section.topic,
                    "title": section.title,
                    "body": section.body,
                    "state": section.state,
                    "created": section.created.isoformat(),
                }
                for section in sections
            ]
        }
    )


@login_required
@require_POST
def section_save(request):
    payload = _json_body(request) or {}
    topic = str(payload.get("topic", "")).strip()
    title = str(payload.get("title", "")).strip()
    body = str(payload.get("body", "")).strip()
    if topic not in ("format", "deadline", "style", "custom") or not title or not body:
        return JsonResponse(
            {"error": "invalid_section", "detail": "Provide topic, title and body"}, status=400
        )
    if len(body) > 4000:
        return JsonResponse({"error": "too_long", "detail": "Keep sections under 4000 characters"},
                            status=400)
    section = Section.objects.create(
        owner=request.user, topic=topic, title=title[:100], body=body
    )
    return JsonResponse({"id": section.pk, "state": section.state}, status=201)


@login_required
@require_POST
def section_transition(request, section_id):
    payload = _json_body(request) or {}
    action = str(payload.get("action", "")).strip()
    section = get_object_or_404(Section, pk=section_id, owner=request.user)
    if action == "publish" and section.state == "draft":
        Section.objects.filter(
            owner=request.user, topic=section.topic, state="published"
        ).update(state="superseded")
        section.state = "published"
    elif action == "retire" and section.state == "published":
        section.state = "retired"
    else:
        return JsonResponse(
            {"error": "invalid_transition", "detail": "Refresh and check the section state"},
            status=400,
        )
    section.save(update_fields=["state"])
    from messaging.models import KnowledgeState

    KnowledgeState.objects.update_or_create(
        owner=request.user, defaults={"current_version": secrets.token_hex(16)}
    )
    return JsonResponse({"id": section.pk, "state": section.state})


# ------------------------------------------------------------------- sandbox intake

DEMO_REF = "local-demo"


def simulate_intake(account, sender, body, *, message_id=None):
    """Push one fictional provider event through the real intake pipeline.

    Used by the sandbox UI, the seed command and acceptance rehearsals. The
    AI drafting hook runs exactly as it would for live provider traffic.
    """
    if not sender or len(sender) > 60 or not body or len(body) > 8000:
        raise ValueError("Enter a fictional sender and a question.")
    stamp = timezone.now()
    message_id = message_id or secrets.token_hex(12)
    if account.channel == Channel.WHATSAPP:
        envelope = {
            "entry": [
                {
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "metadata": {"phone_number_id": account.account_ref},
                                "messages": [
                                    {
                                        "from": sender,
                                        "id": message_id,
                                        "timestamp": str(int(stamp.timestamp())),
                                        "type": "text",
                                        "text": {"body": body},
                                    }
                                ],
                            },
                        }
                    ]
                }
            ]
        }
        summary = whatsapp.process_whatsapp_webhook(envelope, account=account)
        inbound_ids = summary["ingested"] or summary["replayed"]
        inbound = InboundMessage.objects.get(pk=inbound_ids[0])
    else:
        inbound, _created = intake.persist_inbound(
            {
                "channel": account.channel,
                "account_id": account.account_ref,
                "conversation_id": f"gm:{account.account_ref}:{sender}",
                "provider_message_id": message_id,
                "sender_id": sender,
                "recipient_ids": [account.account_ref],
                "received_at": stamp.isoformat(),
                "text": body,
                "flags": [],
            },
            account=account,
        )
    on_inbound(inbound)
    return inbound


@login_required
@require_POST
def simulate_event(request):
    """Push a fictional provider event through the real intake pipeline.

    Used for demos, test connections and acceptance rehearsals; only
    registered accounts for the signed-in owner accept events.
    """
    payload = _json_body(request) or {}
    account = get_object_or_404(
        ChannelAccount, pk=payload.get("connection"), owner=request.user
    )
    sender = str(payload.get("sender", "")).strip()
    body = str(payload.get("body", "")).strip()
    try:
        inbound = simulate_intake(account, sender, body)
    except ValueError as error:
        return JsonResponse({"error": "invalid_event", "detail": str(error)}, status=400)
    bundle = getattr(inbound, "draft_bundle", None)
    return JsonResponse(
        {
            "inbound_ids": [inbound.pk],
            "drafting": bundle.as_review_payload() if bundle else None,
        },
        status=201,
    )


@login_required
@require_safe
def audit_page_events(request):
    events = AuditEvent.objects.filter(actor=request.user).order_by("-created_at")[:30]
    return JsonResponse(
        {
            "events": [
                {
                    "action": event.action,
                    "detail": event.detail,
                    "delivery_state": event.delivery_state,
                    "created_at": event.created_at.isoformat(),
                }
                for event in events
            ]
        }
    )
