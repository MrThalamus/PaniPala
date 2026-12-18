from django.urls import path

from . import views

urlpatterns = [
    path("bills/", views.bills, name="bills"),
    path("bills/<int:pk>/", views.bill_detail, name="bill-detail"),
    path("bills/<int:pk>/accept/", views.bill_accept, name="bill-accept"),
    path("bills/<int:pk>/dispute/", views.bill_dispute, name="bill-dispute"),
    path("bills/<int:pk>/resolve/", views.bill_resolve, name="bill-resolve"),
    path("agreements/", views.agreements, name="agreements"),
    path("agreements/<int:pk>/", views.agreement_detail, name="agreement-detail"),
    path("payments/", views.payments, name="payments"),
    path("payments/<int:pk>/confirm/", views.payment_confirm, name="payment-confirm"),
    path("payments/<int:pk>/reject/", views.payment_reject, name="payment-reject"),
    # Farmers who booked a pump (for the owner's payment form). Routed with billing in Phase 7.
    path("pumps/<int:pk>/farmers/", views.pump_farmers, name="pump-farmers"),
    path("ledger/", views.ledger_view, name="ledger"),
    path("dues/", views.dues, name="dues"),
    path("dues/remind/", views.dues_remind, name="dues-remind"),
]
