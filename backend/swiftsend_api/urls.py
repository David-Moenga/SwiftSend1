from django.contrib import admin
from django.urls import include, path

from .views import health_check


urlpatterns = [
    path("", health_check, name="health-check"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/ussd/", include("ussd.urls")),
    path("api/waitlist/", include("waitlist.urls")),
    path("api/admin/waitlist/", include("waitlist.admin_urls")),
    path("api/", include("transfers.urls")),
]
