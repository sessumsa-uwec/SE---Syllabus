from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils.timezone import now
from icalendar import Calendar

from .models import Assignment, CalendarSubscription, PlannerEvent, SyllabusDocument
from .syllabus_parser import parse_assignments


class SyllabusParserTests(TestCase):
    def test_extracts_assignment_dates_and_optional_metadata(self):
        text = """
        Homework 1 - 09/15/2026 (5%, 2 hours)
        Midterm Exam: October 20, 2026
        Office hours: October 21, 2026
        """
        assignments = parse_assignments(text)

        self.assertEqual(len(assignments), 2)
        self.assertEqual(assignments[0]["name"], "Homework 1")
        self.assertEqual(assignments[0]["due"].isoformat(), "2026-09-15")
        self.assertEqual(assignments[0]["weight"], 5.0)
        self.assertEqual(assignments[0]["hours"], 2.0)

    def test_extracts_weighted_grade_phrases(self):
        text = """
        Project 1 is due October 20, 2026 and is worth 25 percent of your final grade.
        Assignment 2 due 10/25/2026 (weighted at 15%, 3 hours)
        """
        assignments = parse_assignments(text)
        self.assertEqual(assignments[0]["weight"], 25.0)
        self.assertEqual(assignments[1]["weight"], 15.0)

    def test_deduplicates_repeated_assignment_lines(self):
        text = "Assignment 1 due 9/15/2026\nAssignment 1 due 9/15/2026"
        self.assertEqual(len(parse_assignments(text)), 1)

    def test_suggested_start_uses_hours_and_weight(self):
        user = get_user_model().objects.create_user(username="planner-owner")
        assignment = Assignment.objects.create(
            user=user, name="Final project", due=date(2026, 10, 20), hours=6, weight=50
        )
        self.assertEqual(assignment.suggested_start.isoformat(), "2026-10-17")

    def test_higher_weight_starts_earlier(self):
        user = get_user_model().objects.create_user(username="weighted-owner")
        low = Assignment.objects.create(
            user=user, name="Low stakes", due=date(2026, 10, 20), hours=2, weight=5
        )
        high = Assignment.objects.create(
            user=user, name="High stakes", due=date(2026, 10, 20), hours=2, weight=50
        )
        self.assertLess(high.suggested_start, low.suggested_start)

    def test_upload_creates_calendar_assignments(self):
        user = get_user_model().objects.create_user(username="syllabus-owner")
        self.client.force_login(user)
        syllabus = SimpleUploadedFile(
            "course.txt",
            b"Homework 1 - 09/15/2026 (5%, 2 hours)",
            content_type="text/plain",
        )

        response = self.client.post(reverse("planner:syllabi_api"), {"file": syllabus})

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["assignments"][0]["name"], "Homework 1")
        self.assertEqual(Assignment.objects.filter(user=user).count(), 1)
        self.assertEqual(SyllabusDocument.objects.filter(user=user).count(), 1)

    def test_reread_replaces_only_that_documents_assignments(self):
        user = get_user_model().objects.create_user(username="reread-owner")
        self.client.force_login(user)
        syllabus = SimpleUploadedFile(
            "course.txt",
            b"Homework 1 - 09/15/2026 (5%, 2 hours)",
            content_type="text/plain",
        )
        upload = self.client.post(reverse("planner:syllabi_api"), {"file": syllabus})
        document = SyllabusDocument.objects.get(id=upload.json()["document_id"])
        document.file.save(
            "course.txt",
            SimpleUploadedFile(
                "course.txt",
                b"Project 1 - 10/20/2026 (25%, 4 hours)",
                content_type="text/plain",
            ),
            save=True,
        )

        response = self.client.post(
            reverse("planner:reread_document_api", args=[document.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["assignments"][0]["name"], "Project 1")
        self.assertEqual(Assignment.objects.filter(user=user).count(), 1)
        self.assertEqual(Assignment.objects.get(user=user).source, f"syllabus:{document.id}")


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
