"""The team's own hours: outside /finance/, which is the owner's (FIN-007, FIN-032)."""

from django.urls import path

from . import control_views

urlpatterns = [
    path("", control_views.HoursView.as_view(), name="my_hours"),
    path("<uuid:pk>/delete/", control_views.HoursDeleteView.as_view(), name="my_hours_delete"),
]
