from django.urls import path

from . import views

urlpatterns = [
    path("", views.BoostListView.as_view(), name="boosts_list"),
    path("new/", views.BoostCreateView.as_view(), name="boosts_create"),
    path("<uuid:pk>/edit/", views.BoostUpdateView.as_view(), name="boosts_edit"),
    path("<uuid:pk>/delete/", views.BoostDeleteView.as_view(), name="boosts_delete"),
]
