from django.urls import path

from . import views

urlpatterns = [
    path("pumps/", views.pumps, name="pumps"),
    path("pumps/<int:pk>/", views.pump_detail, name="pump-detail"),
    path("pumps/<int:pk>/slots/", views.pump_slots, name="pump-slots"),
    path("plots/", views.plots, name="plots"),
    path("plots/<int:pk>/", views.plot_detail, name="plot-detail"),
]
