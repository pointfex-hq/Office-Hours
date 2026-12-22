from django.conf import settings
from django.db import models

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
