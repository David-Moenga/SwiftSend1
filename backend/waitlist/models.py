from django.db import models


class WaitlistEntry(models.Model):
    """A person who has shown interest in SwiftSend.

    Public signups land here; admins can review the register, export it
    (e.g. CSV) or send updates to interested individuals. Nothing is ever
    sent automatically.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        NOTIFIED = "notified", "Notified"
        CONVERTED = "converted", "Converted"
        UNSUBSCRIBED = "unsubscribed", "Unsubscribed"

    name = models.CharField(max_length=150, blank=True, default="")
    email = models.EmailField(max_length=254, unique=True, db_index=True)
    phone = models.CharField(max_length=32, blank=True, default="")
    message = models.TextField(blank=True, default="")
    source = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="Where this signup came from (e.g. landing-page, footer, register).",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        who = self.name or self.email
        return f"{who} ({self.email})"

    def save(self, *args, **kwargs):
        # Normalize so "Ada@Example.com" and "ada@example.com" are one person.
        self.email = (self.email or "").strip().lower()
        self.name = (self.name or "").strip()
        super().save(*args, **kwargs)
