from django.contrib import admin
from django.urls import include, path

from apps.core import views as core_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", core_views.health, name="health"),
    path("api/applink/", include("apps.applink.urls")),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.pumps.urls")),
    path("api/", include("apps.bookings.urls")),
    path("api/", include("apps.billing.urls")),
    path("api/", include("apps.dashboard.urls")),
    path("api/", include("apps.subscriptions.urls")),
    path("api/", include("apps.notifications.urls")),
    # Dev tools: the views return 404 unless DEV_TOOLS_ENABLED=1.
    path("api/dev/sms/", core_views.dev_sms, name="dev-sms"),
    path("api/dev/sms/inbound/", core_views.dev_sms_inbound, name="dev-sms-inbound"),
    path("api/dev/subscription/notify/", core_views.dev_subscription_notify, name="dev-subscription-notify"),
    path("api/dev/run-jobs/", core_views.dev_run_jobs, name="dev-run-jobs"),
]
