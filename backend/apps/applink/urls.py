from django.urls import re_path

from . import webhooks

# Trailing slash optional: a POST without it must not be redirected.
urlpatterns = [
    re_path(r"^sms/receive/?$", webhooks.sms_receive, name="applink-sms-receive"),
    re_path(r"^sms/report/?$", webhooks.sms_report, name="applink-sms-report"),
    re_path(r"^subscription/notify/?$", webhooks.subscription_notify, name="applink-subscription-notify"),
]
