from django.urls import path

from .views import (
    AdminOverviewView,
    AdminRemittanceListView,
    AdminUserListView,
    CorridorListView,
    CorridorQuoteView,
    RemittanceAdvanceView,
    RemittanceDetailView,
    RemittanceEvidenceView,
    RemittanceListCreateView,
    RemittanceTrackView,
    RemittanceValidateView,
    USSDWebhookView,
    WithdrawalDetailView,
    WithdrawalListCreateView,
)

urlpatterns = [
    path("withdrawals/", WithdrawalListCreateView.as_view(), name="withdrawal-list-create"),
    path("withdrawals/<int:pk>/", WithdrawalDetailView.as_view(), name="withdrawal-detail"),

    # D1: corridor config + transparent pricing
    path("corridors/", CorridorListView.as_view(), name="corridor-list"),
    path("corridors/quote/", CorridorQuoteView.as_view(), name="corridor-quote"),

    # D3: E2E remittance flow + evidence hooks
    path("remittances/", RemittanceListCreateView.as_view(), name="remittance-list-create"),
    path("remittances/<str:reference>/", RemittanceDetailView.as_view(), name="remittance-detail"),
    path("remittances/<str:reference>/advance/", RemittanceAdvanceView.as_view(), name="remittance-advance"),
    path("remittances/<str:reference>/validate/", RemittanceValidateView.as_view(), name="remittance-validate"),
    path("remittances/<str:reference>/evidence/", RemittanceEvidenceView.as_view(), name="remittance-evidence"),

    # Public tracking
    path("track/<str:reference>/", RemittanceTrackView.as_view(), name="remittance-track"),

    # D2: USSD *384# app-side gateway hook
    path("ussd/webhook/", USSDWebhookView.as_view(), name="ussd-webhook"),

    # Admin dashboard
    path("admin/overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("admin/users/", AdminUserListView.as_view(), name="admin-users"),
    path("admin/remittances/", AdminRemittanceListView.as_view(), name="admin-remittances"),
]
