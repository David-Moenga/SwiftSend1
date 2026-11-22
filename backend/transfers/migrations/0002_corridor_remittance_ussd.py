from decimal import Decimal

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import transfers.models


def seed_kenya_corridors(apps, schema_editor):
    Corridor = apps.get_model("transfers", "Corridor")
    defaults = [
        dict(code="UK-KE", name="UK to Kenya (KES)", send_country="GB", send_currency="GBP",
             receive_country="KE", receive_currency="KES", ussd_shortcode="*384#",
             fee_flat=Decimal("1.50"), fee_percent=Decimal("0.50"), exchange_rate=Decimal("165.00000000")),
        dict(code="US-KE", name="USA to Kenya (KES)", send_country="US", send_currency="USD",
             receive_country="KE", receive_currency="KES", ussd_shortcode="*384#",
             fee_flat=Decimal("1.50"), fee_percent=Decimal("0.50"), exchange_rate=Decimal("129.50000000")),
        dict(code="AE-KE", name="UAE to Kenya (KES)", send_country="AE", send_currency="AED",
             receive_country="KE", receive_currency="KES", ussd_shortcode="*384#",
             fee_flat=Decimal("5.50"), fee_percent=Decimal("0.50"), exchange_rate=Decimal("35.25000000")),
    ]
    for item in defaults:
        Corridor.objects.get_or_create(code=item["code"], defaults=item)


class Migration(migrations.Migration):

    dependencies = [
        ("transfers", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Corridor",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.SlugField(max_length=32, unique=True)),
                ("name", models.CharField(max_length=120)),
                ("send_country", models.CharField(help_text="ISO 3166-1 alpha-2 sender country", max_length=2)),
                ("send_currency", models.CharField(max_length=3)),
                ("receive_country", models.CharField(default="KE", max_length=2)),
                ("receive_currency", models.CharField(default="KES", max_length=3)),
                ("anchor_provider", models.CharField(blank=True, max_length=120)),
                ("on_ramp_provider", models.CharField(blank=True, max_length=120)),
                ("payout_provider", models.CharField(blank=True, max_length=120)),
                ("ussd_shortcode", models.CharField(blank=True, default="*384#", max_length=16)),
                ("fee_flat", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12)),
                ("fee_percent", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=5)),
                ("exchange_rate", models.DecimalField(decimal_places=8, default=Decimal("1.00000000"), help_text="Units of receive currency per 1 send currency (transparent pricing).", max_digits=18)),
                ("is_active", models.BooleanField(default=True)),
                ("config", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["send_country", "code"]},
        ),
        migrations.CreateModel(
            name="Remittance",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reference", models.CharField(db_index=True, default=transfers.models.generate_reference, max_length=32, unique=True)),
                ("channel", models.CharField(choices=[("web", "Web"), ("mobile", "Mobile"), ("ussd", "USSD")], default="web", max_length=16)),
                ("sender_name", models.CharField(max_length=120)),
                ("sender_contact", models.CharField(blank=True, max_length=120)),
                ("sender_country", models.CharField(max_length=2)),
                ("recipient_name", models.CharField(max_length=120)),
                ("recipient_contact", models.CharField(max_length=120)),
                ("recipient_country", models.CharField(default="KE", max_length=2)),
                ("recipient_payout_method", models.CharField(default="mobile_money", max_length=64)),
                ("send_amount", models.DecimalField(decimal_places=2, max_digits=12, validators=[django.core.validators.MinValueValidator(Decimal("0.01"))])),
                ("send_currency", models.CharField(max_length=3)),
                ("fee_amount", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12)),
                ("exchange_rate", models.DecimalField(decimal_places=8, default=Decimal("1.00000000"), max_digits=18)),
                ("receive_amount", models.DecimalField(decimal_places=2, default=Decimal("0.00"), max_digits=12)),
                ("receive_currency", models.CharField(default="KES", max_length=3)),
                ("status", models.CharField(choices=[("initiated", "Initiated"), ("on_ramp_pending", "On-ramp pending"), ("on_ramp_confirmed", "On-ramp confirmed"), ("stellar_submitted", "Stellar submitted"), ("stellar_settled", "Stellar settled"), ("destination_anchor_pending", "Destination anchor pending"), ("payout_pending", "KES payout pending"), ("completed", "Completed"), ("failed", "Failed")], db_index=True, default="initiated", max_length=32)),
                ("stellar_tx_hash", models.CharField(blank=True, max_length=128)),
                ("on_ramp_reference", models.CharField(blank=True, max_length=128)),
                ("anchor_reference", models.CharField(blank=True, max_length=128)),
                ("payout_reference", models.CharField(blank=True, max_length=128)),
                ("failure_reason", models.TextField(blank=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("corridor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="remittances", to="transfers.corridor")),
                ("owner", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="remittances", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="RemittanceEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("stage", models.CharField(max_length=32)),
                ("result", models.CharField(choices=[("pending", "Pending"), ("ok", "OK"), ("failed", "Failed")], default="ok", max_length=16)),
                ("provider", models.CharField(blank=True, max_length=120)),
                ("channel", models.CharField(blank=True, max_length=16)),
                ("stellar_tx_hash", models.CharField(blank=True, max_length=128)),
                ("external_reference", models.CharField(blank=True, max_length=128)),
                ("message", models.TextField(blank=True)),
                ("payload", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("remittance", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="events", to="transfers.remittance")),
            ],
            options={"ordering": ["created_at", "id"]},
        ),
        migrations.CreateModel(
            name="USSDSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("shortcode", models.CharField(default="*384#", max_length=16)),
                ("session_external_id", models.CharField(db_index=True, max_length=128)),
                ("msisdn_masked", models.CharField(max_length=32)),
                ("network", models.CharField(blank=True, max_length=64)),
                ("input_text", models.TextField(blank=True)),
                ("state", models.CharField(default="start", max_length=64)),
                ("status", models.CharField(choices=[("active", "Active"), ("completed", "Completed"), ("cancelled", "Cancelled"), ("failed", "Failed")], default="active", max_length=16)),
                ("last_response", models.TextField(blank=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("remittance", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ussd_sessions", to="transfers.remittance")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.RunPython(seed_kenya_corridors, migrations.RunPython.noop),
    ]
