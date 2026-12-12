from django.urls import path

from apps.pumps.views import pump_day

from . import views

urlpatterns = [
    # Owner's day view lives in pumps/views.py; routed here to keep pumps/urls.py unchanged in Phase 6.
    path("pumps/<int:pk>/day/", pump_day, name="pump-day"),
    path("sync/", views.sync, name="sync"),  # offline outbox (Phase 11)
    path("bookings/<int:pk>/live/", views.live, name="booking-live"),
    path("bookings/<int:pk>/events/", views.events, name="booking-events"),
    path("bookings/<int:pk>/no-show/", views.no_show, name="booking-no-show"),
    path("bookings/", views.bookings, name="bookings"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking-detail"),
    path("bookings/<int:pk>/confirm/", views.confirm, name="booking-confirm"),
    path("bookings/<int:pk>/remove/", views.remove, name="booking-remove"),
    path("bookings/<int:pk>/cancel/", views.cancel, name="booking-cancel"),
]
