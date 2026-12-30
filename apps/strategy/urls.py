"""Under /clients/<pk>/ (see apps/clients/urls.py)."""

from django.urls import path

from . import views

urlpatterns = [
    path("dna/", views.DnaView.as_view(), name="client_dna"),
    path("research/", views.ResearchView.as_view(), name="client_research"),
    path("strategy/", views.StrategyView.as_view(), name="client_strategy"),
    path("strategy/plan/", views.MonthPlanView.as_view(), name="client_month_plan"),
    path("identity/", views.IdentityView.as_view(), name="client_identity"),
    path("seasonal/", views.ClientSeasonalView.as_view(), name="client_seasonal"),
]
