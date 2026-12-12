from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/farmer/", views.farmer_dashboard, name="dashboard-farmer"),
    path("dashboard/owner/", views.owner_dashboard, name="dashboard-owner"),
    path("admin/stats/", views.admin_stats, name="admin-stats"),
    path("admin/users/", views.admin_users, name="admin-users"),
    path("admin/users/<int:pk>/", views.admin_user_detail, name="admin-user-detail"),
    path("admin/pumps/", views.admin_pumps, name="admin-pumps"),
    path("admin/sms/", views.admin_sms, name="admin-sms"),
    path("admin/audit/", views.admin_audit, name="admin-audit"),
]
