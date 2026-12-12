from django.urls import path

from . import views

urlpatterns = [
    path("bookings/", views.bookings, name="bookings"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking-detail"),
    path("bookings/<int:pk>/confirm/", views.confirm, name="booking-confirm"),
    path("bookings/<int:pk>/remove/", views.remove, name="booking-remove"),
    path("bookings/<int:pk>/cancel/", views.cancel, name="booking-cancel"),
]
