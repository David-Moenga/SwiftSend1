from django.urls import path

from .views import (
    AdminWaitlistDetailView,
    AdminWaitlistExportView,
    AdminWaitlistListView,
    AdminWaitlistNotifyView,
)

urlpatterns = [
    path("", AdminWaitlistListView.as_view(), name="admin-waitlist-list"),
    path("export/", AdminWaitlistExportView.as_view(), name="admin-waitlist-export"),
    path("notify/", AdminWaitlistNotifyView.as_view(), name="admin-waitlist-notify"),
    path("<int:pk>/", AdminWaitlistDetailView.as_view(), name="admin-waitlist-detail"),
]
