from django.urls import path

from . import views

urlpatterns = [
    path("subscription/", views.subscription, name="subscription"),
    path("subscription/subscribe/", views.subscribe, name="subscription-subscribe"),
    path("subscription/unsubscribe/", views.unsubscribe, name="subscription-unsubscribe"),
    path("subscription/refresh/", views.refresh, name="subscription-refresh"),
]
