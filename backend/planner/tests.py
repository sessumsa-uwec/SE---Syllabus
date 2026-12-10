import json
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils.timezone import now
from icalendar import Calendar
from allauth.mfa.models import Authenticator

from .models import Assignment, CalendarSubscription, PlannerEvent, SyllabusDocument
from .syllabus_parser import parse_assignments


def enable_test_totp(user):
    Authenticator.objects.create(
        user=user,
        type=Authenticator.Type.TOTP,
        data={"secret": "test-secret"},
    )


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

    def test_suggested_start_uses_weight_when_hours_are_missing(self):
        user = get_user_model().objects.create_user(username="estimated-owner")
        assignment = Assignment.objects.create(
            user=user,
            name="Weighted project",
            assignment_type=Assignment.Type.PROJECT,
            due=date(2026, 10, 20),
            weight=25,
        )
        self.assertIsNotNone(assignment.suggested_start_at)

    def test_upload_creates_calendar_assignments(self):
        user = get_user_model().objects.create_user(username="syllabus-owner")
        enable_test_totp(user)
        self.client.force_login(user)
        syllabus = SimpleUploadedFile(
            "course.txt",
            b"Homework 1 - 09/15/2026 (5%, 2 hours)",
            content_type="text/plain",
        )

        response = self.client.post(reverse("planner:syllabi_api"), {"file": syllabus})

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["assignments"][0]["name"], "Homework 1")
        self.assertEqual(response.json()["assignments"][0]["assignment_type"], "task")
        self.assertEqual(Assignment.objects.filter(user=user).count(), 1)
        self.assertEqual(SyllabusDocument.objects.filter(user=user).count(), 1)
        preview = self.client.get(response.json()["preview_url"])
        self.assertEqual(preview.json()["text"], "Homework 1 - 09/15/2026 (5%, 2 hours)")

    def test_assignment_edit_api_persists_changes(self):
        user = get_user_model().objects.create_user(username="assignment-editor")
        enable_test_totp(user)
        assignment = Assignment.objects.create(
            user=user, name="Original", due=date(2026, 10, 20), weight=5, hours=2
        )
        self.client.force_login(user)

        response = self.client.put(
            reverse("planner:assignment_detail_api", args=[assignment.id]),
            data=json.dumps(
                {
                    "name": "Updated assignment",
                    "assignment_type": "quiz",
                    "due": "2026-10-22",
                    "weight": 15,
                    "hours": 3,
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["assignment_type"], "quiz")
        assignment.refresh_from_db()
        self.assertEqual(assignment.name, "Updated assignment")
        self.assertEqual(assignment.assignment_type, Assignment.Type.QUIZ)
        self.assertEqual(assignment.due, date(2026, 10, 22))
        self.assertEqual(float(assignment.weight), 15)
        self.assertEqual(float(assignment.hours), 3)

    def test_syllabus_preview_is_private_to_its_owner(self):
        owner = get_user_model().objects.create_user(username="document-owner")
        document = SyllabusDocument.objects.create(
            user=owner, extracted_text="Private syllabus content"
        )
        viewer = get_user_model().objects.create_user(username="document-viewer")
        enable_test_totp(viewer)
        self.client.force_login(viewer)

        response = self.client.get(
            reverse("planner:document_preview", args=[document.id])
        )

        self.assertEqual(response.status_code, 404)

    def test_reread_replaces_only_that_documents_assignments(self):
        user = get_user_model().objects.create_user(username="reread-owner")
        enable_test_totp(user)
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
        enable_test_totp(self.owner)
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


class OpaqueOriginCsrfTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.user = get_user_model().objects.create_user(username="csrf-user")
        enable_test_totp(self.user)
        self.client.force_login(self.user)

    def get_calendar_csrf_token(self):
        response = self.client.get(reverse("planner:calendar_settings"))
        self.assertEqual(response.status_code, 200)
        return self.client.cookies["csrftoken"].value

    @override_settings(DEBUG=True)
    def test_same_origin_opaque_logout_request_is_allowed_with_csrf_token(self):
        token = self.get_calendar_csrf_token()

        response = self.client.post(
            reverse("account_logout"),
            {"csrfmiddlewaretoken": token},
            HTTP_ORIGIN="null",
            HTTP_SEC_FETCH_SITE="same-origin",
        )

        self.assertEqual(response.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(DEBUG=True)
    def test_same_origin_opaque_logout_still_requires_csrf_token(self):
        self.get_calendar_csrf_token()

        response = self.client.post(
            reverse("account_logout"),
            {},
            HTTP_ORIGIN="null",
            HTTP_SEC_FETCH_SITE="same-origin",
        )

        self.assertEqual(response.status_code, 403)

    @override_settings(DEBUG=True)
    def test_cross_site_opaque_origin_is_still_rejected(self):
        token = self.get_calendar_csrf_token()

        response = self.client.post(
            reverse("account_logout"),
            {"csrfmiddlewaretoken": token},
            HTTP_ORIGIN="null",
            HTTP_SEC_FETCH_SITE="cross-site",
        )

        self.assertEqual(response.status_code, 403)

    @override_settings(DEBUG=False)
    def test_opaque_origin_is_not_allowed_outside_debug(self):
        token = self.get_calendar_csrf_token()

        response = self.client.post(
            reverse("account_logout"),
            {"csrfmiddlewaretoken": token},
            HTTP_ORIGIN="null",
            HTTP_SEC_FETCH_SITE="same-origin",
        )

        self.assertEqual(response.status_code, 403)


class MFAEnforcementTests(TestCase):
    def test_signup_logs_user_in_and_requires_mfa_setup(self):
        response = self.client.post(
            reverse("planner:signup"),
            {
                "username": "new-signup",
                "password1": "Strong-test-password-345!",
                "password2": "Strong-test-password-345!",
            },
        )

        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username="new-signup")
        self.assertEqual(self.client.session.get("_auth_user_id"), str(user.pk))
        self.assertRedirects(
            self.client.get(reverse("planner:home")), reverse("mfa_index")
        )

    def test_sign_in_uses_bootstrap_layout(self):
        response = self.client.get(reverse("account_login"))

        self.assertContains(response, "bootstrap@5.3.3")
        self.assertContains(response, 'class="auth-panel card')
        self.assertNotContains(response, "Syllabus Project home")

    def test_admin_login_uses_allauth_login(self):
        response = self.client.get("/admin/login/")

        self.assertRedirects(
            response,
            "/accounts/login/?next=/admin/",
            fetch_redirect_response=False,
        )

    def test_user_without_totp_is_redirected_to_mfa_setup(self):
        user = get_user_model().objects.create_user(
            username="mfa-required", password="test-password"
        )
        response = self.client.post(
            reverse("account_login"),
            {"login": user.username, "password": "test-password"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session.get("_auth_user_id"), str(user.pk))
        response = self.client.get(reverse("planner:home"))
        self.assertRedirects(response, reverse("mfa_index"))
        mfa_index_response = self.client.get(reverse("mfa_index"))
        self.assertEqual(mfa_index_response.status_code, 200)
        self.assertContains(mfa_index_response, "bootstrap@5.3.3")
        self.assertContains(mfa_index_response, "Syllabus Project home")
        response = self.client.get(reverse("mfa_activate_totp"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("account_reauthenticate")))
        self.assertEqual(
            self.client.get(reverse("account_reauthenticate")).status_code, 200
        )

    def test_login_with_totp_requires_authenticator_challenge(self):
        user = get_user_model().objects.create_user(
            username="mfa-enabled", password="test-password"
        )
        enable_test_totp(user)

        response = self.client.post(
            reverse("account_login"),
            {"login": user.username, "password": "test-password"},
        )

        self.assertRedirects(
            response, reverse("mfa_authenticate"), fetch_redirect_response=False
        )
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(
            self.client.get(reverse("mfa_authenticate")), "bootstrap@5.3.3"
        )
