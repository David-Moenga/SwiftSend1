from django.contrib import admin

from .models import Corridor, Remittance, RemittanceEvent, USSDSession, Withdrawal


@admin.register(Corridor)
class CorridorAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "send_country", "send_currency", "receive_currency", "is_active")
    list_filter = ("is_active", "send_country", "receive_currency")
    search_fields = ("code", "name")


class RemittanceEventInline(admin.TabularInline):
    model = RemittanceEvent
    extra = 0
    readonly_fields = ("stage", "result", "provider", "stellar_tx_hash", "external_reference", "message", "created_at")


@admin.register(Remittance)
class RemittanceAdmin(admin.ModelAdmin):
    list_display = ("reference", "corridor", "channel", "status", "send_amount", "receive_currency", "stellar_tx_hash", "created_at")
    list_filter = ("status", "channel", "corridor")
    search_fields = ("reference", "recipient_name", "recipient_contact", "stellar_tx_hash")
    readonly_fields = ("reference", "created_at", "updated_at", "completed_at")
    inlines = [RemittanceEventInline]


@admin.register(USSDSession)
class USSDSessionAdmin(admin.ModelAdmin):
    list_display = ("shortcode", "session_external_id", "msisdn_masked", "state", "status", "remittance", "created_at")
    list_filter = ("status", "shortcode")
    search_fields = ("session_external_id", "msisdn_masked")


admin.site.register(Withdrawal)
