from django.urls import path

from . import views

urlpatterns = [
    path("bills/", views.bills, name="bills"),
    path("bills/<int:pk>/", views.bill_detail, name="bill-detail"),
]
