from datetime import timezone

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe
from icalendar import Calendar, Event

from .models import CalendarSubscription, PlannerEvent, new_calendar_token


@login_required
@require_safe
def upcoming(request):
    events = PlannerEvent.objects.filter(
        user=request.user, starts_at__gte=now()
    ).order_by("starts_at")
    return render(request, "planner/upcoming.html", {"events": events})


@never_cache
@login_required
@require_safe
def calendar_settings(request):
    subscription, _ = CalendarSubscription.objects.get_or_create(user=request.user)
    feed_path = reverse("planner:calendar_feed", kwargs={"token": subscription.token})
    return render(
        request,
        "planner/calendar_settings.html",
        {"feed_url": request.build_absolute_uri(feed_path)},
    )


@login_required
@require_POST
def reset_calendar_link(request):
    subscription, _ = CalendarSubscription.objects.get_or_create(user=request.user)
    subscription.token = new_calendar_token()
    subscription.save(update_fields=["token"])
    return redirect("planner:calendar_settings")


@never_cache
@require_safe
def calendar_feed(request, token):
    subscription = get_object_or_404(CalendarSubscription, token=token)
    calendar = Calendar()
    calendar.add("prodid", "-//SE Syllabus//Planner//EN")
    calendar.add("version", "2.0")
    calendar.add("x-wr-calname", "Syllabus Planner")

    events = PlannerEvent.objects.filter(user_id=subscription.user_id).order_by("pk")
    for planner_event in events:
        event = Event()
        event.add("uid", f"planner-event-{planner_event.pk}@se-syllabus")
        event.add("summary", planner_event.title)
        event.add("dtstamp", planner_event.updated_at.astimezone(timezone.utc))
        event.add("last-modified", planner_event.updated_at.astimezone(timezone.utc))
        event.add("dtstart", planner_event.starts_at.astimezone(timezone.utc))
        if planner_event.ends_at:
            event.add("dtend", planner_event.ends_at.astimezone(timezone.utc))
        calendar.add_component(event)

    return HttpResponse(calendar.to_ical(), content_type="text/calendar; charset=utf-8")
