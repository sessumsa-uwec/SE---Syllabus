from django.urls import path

from . import views

app_name = "planner"

urlpatterns = [
    path("", views.upcoming, name="upcoming"),
    path("settings/calendar/", views.calendar_settings, name="calendar_settings"),
    path("settings/calendar/reset/", views.reset_calendar_link, name="reset_calendar_link"),
    path("calendar/<str:token>.ics", views.calendar_feed, name="calendar_feed"),
]
