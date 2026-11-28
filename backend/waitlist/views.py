import csv

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import WaitlistEntry
from .serializers import WaitlistEntrySerializer, WaitlistSignupSerializer

DEFAULT_FROM_EMAIL_FALLBACK = "noreply@swiftsend.com"

CSV_FIELDS = (
    "id",
    "name",
    "email",
    "phone",
    "message",
    "source",
    "status",
    "created_at",
    "updated_at",
    "notified_at",
)


def _iso(value):
    return value.isoformat() if value else ""


def _csv_safe(value):
    """Neutralize spreadsheet formula injection in user-provided cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _from_email():
    return getattr(settings, "DEFAULT_FROM_EMAIL", None) or DEFAULT_FROM_EMAIL_FALLBACK


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------


class WaitlistSignupView(APIView):
    """Public waitlist signup. Only `email` is required.

    Signing up twice with the same email is not an error; the caller gets a
    200 with `already_registered: true` and the existing entry is untouched
    (except blank name/phone/source fields are filled in if provided).
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = WaitlistSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Honeypot tripped: pretend success, save nothing.
        if data.get("website"):
            return Response(
                {"status": "ok", "already_registered": False},
                status=status.HTTP_201_CREATED,
            )

        email = data["email"]
        name = data.get("name", "")
        phone = data.get("phone", "")
        message = data.get("message", "")
        source = data.get("source", "")

        try:
            with transaction.atomic():
                entry, created = WaitlistEntry.objects.get_or_create(
                    email=email,
                    defaults={
                        "name": name,
                        "phone": phone,
                        "message": message,
                        "source": source,
                    },
                )
        except IntegrityError:
            # Concurrent duplicate insert; treat as already registered.
            entry = WaitlistEntry.objects.get(email=email)
            created = False

        if not created:
            # Fill in any previously blank optional details; don't overwrite.
            updates = []
            for field, value in (("name", name), ("phone", phone), ("source", source)):
                if value and not getattr(entry, field):
                    setattr(entry, field, value)
                    updates.append(field)
            if updates:
                entry.save(update_fields=[*updates, "updated_at"])

        payload = WaitlistEntrySerializer(entry).data
        payload["already_registered"] = not created
        return Response(
            payload,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------


class AdminWaitlistListView(generics.ListAPIView):
    """The waitlist register. Staff only.

    Query params:
      - status: filter by `pending` / `notified` / `converted` / `unsubscribed`
      - search: case-insensitive match on name, email, phone or source
    """

    permission_classes = [IsAdminUser]
    serializer_class = WaitlistEntrySerializer

    def get_queryset(self):
        qs = WaitlistEntry.objects.all()
        status_filter = (self.request.query_params.get("status") or "").strip()
        if status_filter:
            qs = qs.filter(status=status_filter)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            from django.db.models import Q

            qs = qs.filter(
                Q(name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
                | Q(source__icontains=search)
            )
        return qs


class AdminWaitlistDetailView(generics.RetrieveUpdateAPIView):
    """Retrieve or update a waitlist entry (e.g. change `status`). Staff only."""

    permission_classes = [IsAdminUser]
    serializer_class = WaitlistEntrySerializer
    queryset = WaitlistEntry.objects.all()


class AdminWaitlistExportView(APIView):
    """Download the register as CSV so it can be used to send updates. Staff only."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        qs = WaitlistEntry.objects.all()
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            qs = qs.filter(status=status_filter)

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="swiftsend-waitlist.csv"'

        writer = csv.writer(response)
        writer.writerow(CSV_FIELDS)
        for entry in qs.iterator():
            writer.writerow(
                [
                    entry.id,
                    _csv_safe(entry.name),
                    _csv_safe(entry.email),
                    _csv_safe(entry.phone),
                    _csv_safe(entry.message),
                    _csv_safe(entry.source),
                    _csv_safe(entry.status),
                    _iso(entry.created_at),
                    _iso(entry.updated_at),
                    _iso(entry.notified_at),
                ]
            )
        return response


class AdminWaitlistNotifyView(APIView):
    """Send an email to individuals on the waitlist. Staff only. Never automatic.

    Body:
      - subject (required)
      - message (required, plain text)
      - ids (optional list of waitlist entry ids; default = everyone eligible)
      - only_pending (optional bool; default false)
      - dry_run (optional bool; default false — report recipients, send nothing)

    Recipients exclude anyone marked `unsubscribed`. Each person receives an
    individual email; addresses are never shared between recipients. Successful
    sends stamp `notified_at`, and `pending` entries move to `notified`.
    Email delivery requires SMTP to be configured; failures are counted and
    reported honestly.
    """

    permission_classes = [IsAdminUser]

    def post(self, request):
        subject = (request.data.get("subject") or "").strip()
        message = (request.data.get("message") or "").strip()
        if not subject:
            return Response({"subject": ["This field is required."]}, status=status.HTTP_400_BAD_REQUEST)
        if not message:
            return Response({"message": ["This field is required."]}, status=status.HTTP_400_BAD_REQUEST)

        ids = request.data.get("ids")
        only_pending = bool(request.data.get("only_pending"))
        dry_run = bool(request.data.get("dry_run"))

        qs = WaitlistEntry.objects.exclude(status=WaitlistEntry.Status.UNSUBSCRIBED)
        if only_pending:
            qs = qs.filter(status=WaitlistEntry.Status.PENDING)
        if ids is not None:
            if not isinstance(ids, list):
                return Response({"ids": ["Must be a list of waitlist entry ids."]}, status=status.HTTP_400_BAD_REQUEST)
            try:
                ids = [int(i) for i in ids]
            except (TypeError, ValueError):
                return Response({"ids": ["Must be a list of integer ids."]}, status=status.HTTP_400_BAD_REQUEST)
            qs = qs.filter(id__in=ids)

        recipients = list(qs)
        if dry_run:
            return Response(
                {
                    "dry_run": True,
                    "recipients": len(recipients),
                    "emails": [e.email for e in recipients],
                }
            )

        from_email = _from_email()
        sent = 0
        failed = 0
        errors = []

        for entry in recipients:
            try:
                send_mail(
                    subject=subject,
                    message=message,
                    from_email=from_email,
                    recipient_list=[entry.email],
                    fail_silently=False,
                )
            except Exception as exc:  # noqa: BLE001 - report honestly, keep going
                failed += 1
                errors.append({"email": entry.email, "error": str(exc)})
                continue

            sent += 1
            entry.notified_at = timezone.now()
            if entry.status == WaitlistEntry.Status.PENDING:
                entry.status = WaitlistEntry.Status.NOTIFIED
            entry.save(update_fields=["notified_at", "status", "updated_at"])

        return Response(
            {
                "recipients": len(recipients),
                "sent": sent,
                "failed": failed,
                "errors": errors,
            },
            status=status.HTTP_200_OK,
        )
