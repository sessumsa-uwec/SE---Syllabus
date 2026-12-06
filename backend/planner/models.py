import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def new_calendar_token():
    return secrets.token_urlsafe(32)


class CalendarSubscription(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token = models.CharField(
        max_length=255, unique=True, default=new_calendar_token, editable=False
    )


class PlannerEvent(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "End time must be after start time."})

    def __str__(self):
        return self.title
