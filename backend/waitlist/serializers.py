from rest_framework import serializers

from .models import WaitlistEntry


class WaitlistEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = WaitlistEntry
        fields = (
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
        read_only_fields = (
            "id",
            "email",
            "created_at",
            "updated_at",
            "notified_at",
        )


class WaitlistSignupSerializer(serializers.Serializer):
    """Public signup payload. Only `email` is required."""

    name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    email = serializers.EmailField(max_length=254)
    phone = serializers.CharField(
        max_length=32, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    message = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    source = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default="", trim_whitespace=True
    )
    # Honeypot: humans never see or fill this; bots usually do.
    # Accepted but silently ignored.
    website = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default="", trim_whitespace=True
    )

    def validate_email(self, value):
        return value.strip().lower()
