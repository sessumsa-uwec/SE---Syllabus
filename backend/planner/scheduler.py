from datetime import datetime, time, timedelta
from math import ceil

from django.utils import timezone

from .models import PlannerEvent, StudyPreferences


def estimated_hours(assignment):
    """Return explicit hours or a reasonable estimate from type and weight."""
    if assignment.hours:
        return float(assignment.hours)

    base_hours = {
        "quiz": 1.5,
        "test": 3.0,
        "project": 6.0,
        "paper": 6.0,
        "lab": 3.0,
        "presentation": 3.0,
    }.get(getattr(assignment, "assignment_type", "task"), 2.0)
    weight = min(max(float(assignment.weight or 0), 0), 100)
    return round(base_hours * (1 + weight / 100), 1)


def suggested_start_at(assignment):
    """Schedule an assignment backward into the user's available time.

    Grade weight is preparation lead time; estimated hours still determine
    how many study blocks are needed.
    """
    if not assignment.due:
        return None

    preferences, _ = StudyPreferences.objects.get_or_create(user=assignment.user)

    def as_time(value):
        return datetime.strptime(value, "%H:%M").time() if isinstance(value, str) else value
    weight = min(max(float(assignment.weight or 0), 0), 100)
    buffer_days = ceil(weight / 25) if weight else 0
    cursor = assignment.due - timedelta(days=buffer_days)
    remaining_minutes = ceil(estimated_hours(assignment) * 60)
    earliest_used = None

    for day_offset in range(90):
        day = cursor - timedelta(days=day_offset)
        weekday = day.weekday()
        if weekday < 5:
            start_time, end_time = as_time(preferences.weekday_start), as_time(preferences.weekday_end)
        elif weekday == 5:
            start_time, end_time = as_time(preferences.saturday_start), as_time(preferences.saturday_end)
        else:
            start_time, end_time = as_time(preferences.sunday_start), as_time(preferences.sunday_end)

        window_start = timezone.make_aware(datetime.combine(day, start_time))
        window_end = timezone.make_aware(datetime.combine(day, end_time))
        if window_end <= window_start:
            continue

        busy = PlannerEvent.objects.filter(
            user=assignment.user,
            starts_at__lt=window_end,
            ends_at__gt=window_start,
        ).order_by("starts_at")
        segments = []
        segment_end = window_end
        for event in reversed(list(busy)):
            event_end = event.ends_at or event.starts_at
            if event_end < segment_end:
                segments.append((max(window_start, event_end), segment_end))
            segment_end = min(segment_end, event.starts_at)
        if segment_end > window_start:
            segments.append((window_start, segment_end))

        for segment_start, segment_end in segments:
            available = int((segment_end - segment_start).total_seconds() // 60)
            used = min(remaining_minutes, available)
            earliest_used = segment_end - timedelta(minutes=used)
            remaining_minutes -= used
            if remaining_minutes <= 0:
                return earliest_used

    return earliest_used
