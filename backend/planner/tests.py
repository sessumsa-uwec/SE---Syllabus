from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils.timezone import now
from icalendar import Calendar

from .models import CalendarSubscription, PlannerEvent


class CalendarFeedTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(username="owner", is_staff=True)
        self.other_user = users.create_user(username="other")
        self.subscription = CalendarSubscription.objects.create(user=self.owner)
        self.url = reverse("planner:calendar_feed", args=[self.subscription.token])
        self.event = PlannerEvent.objects.create(
            user=self.owner, title="Project deadline", starts_at=now() + timedelta(days=1)
        )
        PlannerEvent.objects.create(
            user=self.other_user, title="Private deadline", starts_at=self.event.starts_at
        )

    def feed_events(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["Content-Type"].startswith("text/calendar"))
        return Calendar.from_ical(response.content).walk("VEVENT")

    def test_deadline_edit_keeps_uid_and_updates_feed(self):
        original, = self.feed_events()
        self.assertEqual(str(original["SUMMARY"]), "Project deadline")
        self.assertNotIn("DTEND", original)
        self.event.starts_at = self.event.starts_at.replace(microsecond=0) + timedelta(days=1)
        self.event.save()

        updated, = self.feed_events()
        self.assertEqual(updated["UID"], original["UID"])
        self.assertNotEqual(updated.decoded("DTSTART"), original.decoded("DTSTART"))
        self.assertEqual(updated.decoded("DTSTART"), self.event.starts_at)

    def test_reset_revokes_old_link_and_keeps_feed_on_new_link(self):
        settings_url = reverse("planner:calendar_settings")
        reset_url = reverse("planner:reset_calendar_link")
        self.assertEqual(self.client.get(settings_url).status_code, 302)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(settings_url), self.url)
        self.assertEqual(self.client.get(reset_url).status_code, 405)
        self.assertRedirects(self.client.post(reset_url), settings_url)
        self.assertEqual(self.client.get(self.url).status_code, 404)

        self.subscription.refresh_from_db()
        self.url = reverse("planner:calendar_feed", args=[self.subscription.token])
        self.client.logout()
        self.assertEqual(len(self.feed_events()), 1)
