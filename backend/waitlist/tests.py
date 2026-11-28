import csv
import io

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from .models import WaitlistEntry

User = get_user_model()


LOCMEM = override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")


class WaitlistSignupTests(APITestCase):
    def test_public_signup_creates_entry_with_only_email(self):
        response = self.client.post("/api/waitlist/", {"email": "Ada@Example.com"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["email"], "ada@example.com")
        self.assertFalse(response.data["already_registered"])
        entry = WaitlistEntry.objects.get()
        self.assertEqual(entry.email, "ada@example.com")
        self.assertEqual(entry.status, WaitlistEntry.Status.PENDING)

    def test_public_signup_does_not_require_authentication(self):
        response = self.client.post(
            "/api/waitlist/",
            {"name": "Grace Hopper", "email": "grace@example.com", "phone": "+254700000000", "source": "landing-page"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        entry = WaitlistEntry.objects.get(email="grace@example.com")
        self.assertEqual(entry.name, "Grace Hopper")
        self.assertEqual(entry.phone, "+254700000000")
        self.assertEqual(entry.source, "landing-page")

    def test_invalid_email_is_rejected(self):
        response = self.client.post("/api/waitlist/", {"email": "not-an-email"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(WaitlistEntry.objects.count(), 0)

    def test_missing_email_is_rejected(self):
        response = self.client.post("/api/waitlist/", {"name": "No Email"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(WaitlistEntry.objects.count(), 0)

    def test_duplicate_email_is_not_an_error_and_does_not_duplicate(self):
        WaitlistEntry.objects.create(name="Ada", email="ada@example.com")

        response = self.client.post(
            "/api/waitlist/",
            {"name": "Ada L", "email": "ADA@example.com"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["already_registered"])
        self.assertEqual(WaitlistEntry.objects.count(), 1)
        # Existing name is not overwritten.
        self.assertEqual(WaitlistEntry.objects.get().name, "Ada")

    def test_duplicate_signup_fills_previously_blank_optional_fields(self):
        WaitlistEntry.objects.create(email="ada@example.com")

        self.client.post(
            "/api/waitlist/",
            {"name": "Ada Lovelace", "email": "ada@example.com", "source": "footer"},
            format="json",
        )

        entry = WaitlistEntry.objects.get()
        self.assertEqual(entry.name, "Ada Lovelace")
        self.assertEqual(entry.source, "footer")

    def test_honeypot_signup_is_accepted_but_not_saved(self):
        response = self.client.post(
            "/api/waitlist/",
            {"email": "bot@example.com", "website": "http://spam.example"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(WaitlistEntry.objects.count(), 0)

    def test_invalid_bearer_token_does_not_block_public_signup(self):
        response = self.client.post(
            "/api/waitlist/",
            {"email": "ada@example.com"},
            format="json",
            HTTP_AUTHORIZATION="Bearer not-a-real-token",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)


class WaitlistAdminTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin@example.com", email="admin@example.com", password="Strong!pass123", is_staff=True
        )
        self.regular = User.objects.create_user(
            username="user@example.com", email="user@example.com", password="Strong!pass123"
        )
        self.entry = WaitlistEntry.objects.create(
            name="Ada Lovelace", email="ada@example.com", phone="+254700000001", source="landing-page"
        )

    def authorize(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}")

    # --- access control -------------------------------------------------

    def test_admin_list_requires_authentication(self):
        response = self.client.get("/api/admin/waitlist/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_admin_list_forbidden_for_non_admins(self):
        self.authorize(self.regular)
        response = self.client.get("/api/admin/waitlist/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_public_signup_does_not_grant_admin_list_access(self):
        self.client.post("/api/waitlist/", {"email": "someone@example.com"}, format="json")
        response = self.client.get("/api/admin/waitlist/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # --- list / detail --------------------------------------------------

    def test_admin_can_list_entries(self):
        self.authorize(self.admin)
        response = self.client.get("/api/admin/waitlist/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        emails = [item["email"] for item in response.data]
        self.assertIn("ada@example.com", emails)

    def test_admin_list_filters_by_status_and_search(self):
        WaitlistEntry.objects.create(email="grace@example.com", name="Grace", status=WaitlistEntry.Status.NOTIFIED)
        self.authorize(self.admin)

        pending = self.client.get("/api/admin/waitlist/?status=pending").data
        self.assertEqual([i["email"] for i in pending], ["ada@example.com"])

        notified = self.client.get("/api/admin/waitlist/?status=notified").data
        self.assertEqual([i["email"] for i in notified], ["grace@example.com"])

        search = self.client.get("/api/admin/waitlist/?search=lovelace").data
        self.assertEqual([i["email"] for i in search], ["ada@example.com"])

    def test_admin_can_update_status(self):
        self.authorize(self.admin)
        response = self.client.patch(
            f"/api/admin/waitlist/{self.entry.pk}/", {"status": "converted"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, WaitlistEntry.Status.CONVERTED)

    def test_admin_update_rejects_invalid_status(self):
        self.authorize(self.admin)
        response = self.client.patch(
            f"/api/admin/waitlist/{self.entry.pk}/", {"status": "bogus"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # --- CSV export -----------------------------------------------------

    def test_admin_csv_export(self):
        self.authorize(self.admin)
        response = self.client.get("/api/admin/waitlist/export/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response["Content-Type"].startswith("text/csv"))
        self.assertIn("attachment", response["Content-Disposition"])

        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8"))))
        self.assertEqual(rows[0], list(("id", "name", "email", "phone", "message", "source", "status", "created_at", "updated_at", "notified_at")))
        self.assertEqual(len(rows), 2)
        self.assertIn("ada@example.com", rows[1])

    def test_csv_export_forbidden_for_non_admins(self):
        self.authorize(self.regular)
        response = self.client.get("/api/admin/waitlist/export/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # --- notify ---------------------------------------------------------

    @LOCMEM
    def test_admin_notify_sends_individual_email_and_marks_notified(self):
        WaitlistEntry.objects.create(email="grace@example.com", name="Grace")
        WaitlistEntry.objects.create(email="hopper@example.com", status=WaitlistEntry.Status.UNSUBSCRIBED)
        self.authorize(self.admin)

        response = self.client.post(
            "/api/admin/waitlist/notify/",
            {"subject": "We're live!", "message": "SwiftSend is now open."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["sent"], 2)  # ada + grace; unsubscribed excluded
        self.assertEqual(response.data["failed"], 0)
        self.assertEqual(len(mail.outbox), 2)

        recipients = sorted(m.to[0] for m in mail.outbox)
        self.assertEqual(recipients, ["ada@example.com", "grace@example.com"])
        for outgoing in mail.outbox:
            self.assertEqual(len(outgoing.to), 1)  # individual sends, no shared addresses
            self.assertEqual(outgoing.subject, "We're live!")

        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, WaitlistEntry.Status.NOTIFIED)
        self.assertIsNotNone(self.entry.notified_at)

        unsubscribed = WaitlistEntry.objects.get(email="hopper@example.com")
        self.assertIsNone(unsubscribed.notified_at)

    @LOCMEM
    def test_notify_can_target_specific_ids_and_only_pending(self):
        grace = WaitlistEntry.objects.create(email="grace@example.com")
        WaitlistEntry.objects.create(email="hopper@example.com", status=WaitlistEntry.Status.NOTIFIED)
        self.authorize(self.admin)

        by_id = self.client.post(
            "/api/admin/waitlist/notify/",
            {"subject": "Hi", "message": "Hello", "ids": [grace.pk]},
            format="json",
        )
        self.assertEqual(by_id.data["sent"], 1)
        self.assertEqual(mail.outbox[-1].to, ["grace@example.com"])

        pending_only = self.client.post(
            "/api/admin/waitlist/notify/",
            {"subject": "Hi", "message": "Hello", "only_pending": True},
            format="json",
        )
        # grace was moved to notified by the previous call; hopper was already notified
        self.assertEqual(pending_only.data["sent"], 1)  # ada only

    @LOCMEM
    def test_notify_dry_run_sends_nothing(self):
        self.authorize(self.admin)
        response = self.client.post(
            "/api/admin/waitlist/notify/",
            {"subject": "Hi", "message": "Hello", "dry_run": True},
            format="json",
        )

        self.assertTrue(response.data["dry_run"])
        self.assertEqual(response.data["recipients"], 1)
        self.assertEqual(mail.outbox, [])
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, WaitlistEntry.Status.PENDING)

    def test_notify_requires_subject_and_message(self):
        self.authorize(self.admin)

        missing_subject = self.client.post("/api/admin/waitlist/notify/", {"message": "x"}, format="json")
        missing_message = self.client.post("/api/admin/waitlist/notify/", {"subject": "x"}, format="json")

        self.assertEqual(missing_subject.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(missing_message.status_code, status.HTTP_400_BAD_REQUEST)

    def test_notify_forbidden_for_non_admins(self):
        self.authorize(self.regular)
        response = self.client.post(
            "/api/admin/waitlist/notify/", {"subject": "x", "message": "y"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    @LOCMEM
    def test_notify_reports_send_failures_without_marking_notified(self):
        self.authorize(self.admin)
        with override_settings(EMAIL_HOST=""):
            # Break the backend for this call so sends fail.
            with override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend"):
                response = self.client.post(
                    "/api/admin/waitlist/notify/",
                    {"subject": "x", "message": "y"},
                    format="json",
                )

        self.assertEqual(response.data["sent"], 0)
        self.assertEqual(response.data["failed"], 1)
        self.assertTrue(response.data["errors"])
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status, WaitlistEntry.Status.PENDING)
        self.assertIsNone(self.entry.notified_at)
