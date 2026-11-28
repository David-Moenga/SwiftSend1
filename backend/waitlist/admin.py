from django.contrib import admin

from .models import WaitlistEntry


@admin.register(WaitlistEntry)
class WaitlistEntryAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "phone", "source", "status", "created_at", "notified_at")
    list_filter = ("status", "source", "created_at")
    search_fields = ("name", "email", "phone", "message", "source")
    readonly_fields = ("created_at", "updated_at", "notified_at")
    ordering = ("-created_at",)
