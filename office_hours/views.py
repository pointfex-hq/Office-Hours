import json
import secrets

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import RequestDataTooBig
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Channel, Message, Reservation
from .service import active, audit, cancel_pending, eligible, ingest, render_draft, reserve


def validate(data):
    if not isinstance(data, dict):
        raise ValueError
    for key in ("account_id", "conversation_id", "sender_id", "provider_message_id", "channel"):
        if not isinstance(data[key], str) or not 0 < len(data[key].strip()) <= (128 if key == "account_id" else 255):
            raise ValueError
    if not isinstance(data["text"], str) or len(data["text"]) > 8000:
        raise ValueError
    for key in ("recipient_ids", "flags"):
        if not isinstance(data[key], list) or not all(isinstance(v, str) for v in data[key]):
            raise ValueError
    when = parse_datetime(data["received_at"])
    if not when or timezone.is_naive(when) or when > timezone.now():
        raise ValueError
    data["received_at"] = when


@csrf_exempt
@require_POST
def intake(request):
    secret = settings.N8N_SHARED_SECRET
    if not secret or not secrets.compare_digest(
        request.headers.get("Authorization", "").encode(), ("Bearer " + secret).encode()
    ):
        return JsonResponse({"error": "unauthorized"}, status=403)
    if request.content_type != "application/json":
        return JsonResponse({"error": "invalid payload"}, status=400)
    try:
        packet = request.read(65537)
        if len(packet) > 65536:
            return JsonResponse({"error": "payload too large"}, status=413)
        data = json.loads(packet)
        validate(data)
        channel = Channel.objects.get(kind=data["channel"], account=data["account_id"], connected=True)
        item, created = ingest(channel.pk, data)
    except RequestDataTooBig:
        return JsonResponse({"error": "payload too large"}, status=413)
    except (ValueError, TypeError, KeyError, OverflowError, Channel.DoesNotExist):
        return JsonResponse({"error": "invalid input or inactive channel"}, status=400)
    return JsonResponse({"inbound_id": item.pk, "created": created}, status=201 if created else 200)


@login_required
@never_cache
def inbox(request):
    items = Message.objects.filter(channel__owner=request.user).select_related(
        "channel", "conversation", "evidence", "reservation"
    ).exclude(status="suppressed").order_by("-created")
    sources = list(request.user.section_set.order_by("-pk")[:30])
    style = active(request.user, "style")
    for section in sources:
        section.email = render_draft("gmail", section, style)
    return render(request, "inbox.html", {
        "items": items[:100], "channels": request.user.channel_set.order_by("kind"),
        "has_practice_channels": request.user.channel_set.filter(connected=True).exists(),
        "sources": sources,
        "pending": items.filter(status="review").count(), "held": items.filter(status="held").count(),
        "events": request.user.event_set.order_by("-pk")[:12],
        "error": request.session.pop("error", ""),
    })


def source_action(user, form, action):
    if action == "save":
        topic = form["topic"]
        text = form["body"].strip()
        if topic not in ("format", "deadline", "style") or not text or len(text) > 1200:
            raise ValueError("Check the section topic and body.")
        if topic == "style" and (text.count("|") != 1 or not all(x.strip() for x in text.split("|"))):
            raise ValueError("Use greeting|sign-off for style.")
        user.section_set.create(topic=topic, title=form["title"].strip()[:100], body=text)
        return
    section = get_object_or_404(user.section_set, pk=int(form["source"]))
    if action == "publish" and section.state == "draft":
        user.section_set.filter(topic=section.topic, state="published").update(state="superseded")
        section.state = "published"
    elif action == "retire" and section.state == "published":
        section.state = "retired"
    else:
        raise ValueError("The section has changed. Refresh and check its state.")
    section.save()
    affected = Message.objects.filter(channel__owner=user)
    if section.topic != "style":
        affected = affected.filter(evidence__topic=section.topic)
    cancel_pending(affected, reason="source_changed")


def channel_action(ch, form, action):
    if action == "simulate":
        sender, body = form["sender"].strip(), form["body"].strip()
        if not sender or len(sender) > 120 or not body or len(body) > 8000:
            raise ValueError("Use a fictional sender and message.")
        ingest(ch.pk, {"provider_message_id": secrets.token_hex(12), "sender_id": sender,
                       "text": body, "flags": [], "conversation_id": sender,
                       "recipient_ids": [ch.account], "received_at": timezone.now()})
        return
    if int(form["version"]) != ch.version:
        raise ValueError("Channel settings have changed.")
    if action == "pause":
        ch.paused = not ch.paused
    elif action == "disconnect":
        ch.connected = False
    elif action == "policy":
        contacts = list(dict.fromkeys(x.strip() for x in form["contacts"].split(",") if x.strip()))
        if len(contacts) > 100 or any(len(contact) > 255 for contact in contacts):
            raise ValueError("Check the number and length of allowed sender IDs.")
        ch.contacts = contacts
        ch.topics = [x for x in ("format", "deadline") if x in form]
        ch.automatic = form.get("mode") == "auto"
    else:
        raise ValueError("Unknown channel action.")
    ch.version += 1
    ch.save()
    cancel_pending(ch.message_set.all(), reason="policy_changed")


def review_action(ch, form, action):
    item = get_object_or_404(ch.message_set.select_for_update(), pk=int(form["item"]))
    if item.revision != int(form["revision"]) or item.status in ("dismissed", "taken", "simulated", "expired"):
        raise ValueError("This item changed. Review the current state.")
    if action in ("approve", "simulate_dispatch") and form.get("draft", item.draft).replace("\r\n", "\n") != item.draft:
        raise ValueError("Save your edits before approval.")
    if action == "approve" and item.status == "review":
        reserve(item, "instructor")
        return
    if action == "simulate_dispatch" and item.status == "queued":
        if not eligible(item, timezone.now()):
            raise ValueError("Blocked by a newer message, changed policy, source or expired window.")
        updated = Reservation.objects.filter(message=item, revision=item.revision, state="queued").update(state="simulated")
        if not updated:
            raise ValueError("Reservation is no longer active.")
        item.status = "simulated"
    elif action in ("dismiss", "takeover", "edit"):
        cancel_pending(ch.message_set.filter(pk=item.pk), reason="review_mode")
        if action == "edit":
            text = form["draft"].strip().replace("\r\n", "\n")
            if not item.draft or not 0 < len(text) <= 4000:
                raise ValueError("A supported draft is required.")
            item.draft, item.edited, item.status = text, True, "review"
            item.revision += 1
        elif action == "takeover":
            item.conversation.human = True
            item.conversation.save()
            cancel_pending(item.conversation.message_set.all(), reason="human_request")
            item.status = "taken"
        else:
            item.status = "dismissed"
    else:
        raise ValueError("That action is unavailable.")
    item.save()
    audit(item, action)


@login_required
@require_POST
def change(request):
    form = request.POST
    action = form.get("action")
    try:
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            channels = user.channel_set.select_for_update().order_by("pk")
            if action in ("save", "publish", "retire"):
                list(channels)
                source_action(user, form, action)
            else:
                ch = get_object_or_404(channels, pk=int(form["channel"]))
                if "item" in form:
                    review_action(ch, form, action)
                else:
                    channel_action(ch, form, action)
    except (ValueError, KeyError) as error:
        request.session["error"] = str(error) if isinstance(error, ValueError) else "Incomplete form."
    return redirect("inbox")
