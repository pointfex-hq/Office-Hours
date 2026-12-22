from django.conf import settings
from django.db import models


class Channel(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=[("gmail", "Gmail"), ("whatsapp", "WhatsApp")])
    account = models.CharField(max_length=128)
    connected = models.BooleanField(default=False)
    paused = models.BooleanField(default=False)
    automatic = models.BooleanField(default=False)
    contacts = models.JSONField(default=list)
    topics = models.JSONField(default=list)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = [("kind", "account"), ("owner", "kind")]


class Conversation(models.Model):
    channel = models.ForeignKey(Channel, on_delete=models.CASCADE)
    external_id = models.CharField(max_length=255)
    human = models.BooleanField(default=False)

    class Meta:
        unique_together = [("channel", "external_id")]


class Section(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    topic = models.CharField(max_length=32)
    title = models.CharField(max_length=100)
    body = models.TextField()
    state = models.CharField(max_length=16, default="draft")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "topic"], condition=models.Q(state="published"),
                                    name="one_published_section_per_topic")
        ]


class Message(models.Model):
    channel = models.ForeignKey(Channel, on_delete=models.CASCADE)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE)
    provider_id = models.CharField(max_length=255)
    sender = models.CharField(max_length=255)
    received = models.DateTimeField()
    created = models.DateTimeField(auto_now_add=True)
    body = models.TextField()
    reason = models.CharField(max_length=64)
    draft = models.TextField(blank=True)
    evidence = models.ForeignKey(Section, null=True, on_delete=models.PROTECT)
    style = models.ForeignKey(Section, null=True, related_name="styled", on_delete=models.PROTECT)
    revision = models.PositiveIntegerField(default=1)
    policy = models.PositiveIntegerField()
    status = models.CharField(max_length=24, default="review")
    edited = models.BooleanField(default=False)

    class Meta:
        unique_together = [("channel", "provider_id")]


class Reservation(models.Model):
    message = models.OneToOneField(Message, on_delete=models.CASCADE)
    revision = models.PositiveIntegerField()
    state = models.CharField(max_length=24, default="queued")
    actor = models.CharField(max_length=32)
    created = models.DateTimeField(auto_now_add=True)


class Event(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    item = models.PositiveBigIntegerField()
    action = models.CharField(max_length=48)
    revision = models.PositiveIntegerField()
    evidence_id = models.PositiveBigIntegerField(null=True)
    created = models.DateTimeField(auto_now_add=True)
