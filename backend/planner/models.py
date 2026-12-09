import secrets
from datetime import timedelta
from math import ceil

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


class Assignment(models.Model):
    class Type(models.TextChoices):
        TASK = "task", "Task"
        QUIZ = "quiz", "Quiz"
        TEST = "test", "Test"
        PROJECT = "project", "Project"
        PAPER = "paper", "Paper"
        LAB = "lab", "Lab"
        PRESENTATION = "presentation", "Presentation"
        OTHER = "other", "Other"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=200)
    assignment_type = models.CharField(
        max_length=16, choices=Type.choices, default=Type.TASK
    )
    due = models.DateField(blank=True, null=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    hours = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    source = models.CharField(max_length=32, default="manual")
    external_id = models.CharField(max_length=128, blank=True, default="")

    @property
    def suggested_start(self):
        from .scheduler import suggested_start_at

        start_at = suggested_start_at(self)
        return start_at.date() if start_at else None

    @property
    def suggested_start_at(self):
        from .scheduler import suggested_start_at

        return suggested_start_at(self)

    def __str__(self):
        return self.name


class SyllabusDocument(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    file = models.FileField(upload_to="syllabi/")
    extracted_text = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.file.name


class CanvasIntegration(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    base_url = models.URLField(default="https://canvas.instructure.com")
    api_token = models.CharField(max_length=255)
    connected_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Canvas for {self.user}"


class StudyPreferences(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    weekday_start = models.TimeField(default="18:00")
    weekday_end = models.TimeField(default="21:00")
    saturday_start = models.TimeField(default="10:00")
    saturday_end = models.TimeField(default="14:00")
    sunday_start = models.TimeField(default="14:00")
    sunday_end = models.TimeField(default="18:00")

    def __str__(self):
        return f"Study schedule for {self.user}"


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
