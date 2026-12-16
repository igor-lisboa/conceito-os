from django.urls import path

from . import campaign_views, views

urlpatterns = [
    path("", views.ClientListView.as_view(), name="client_list"),
    path("new/", views.ClientCreateView.as_view(), name="client_create"),
    path("<uuid:pk>/", views.ClientDetailView.as_view(), name="client_detail"),
    path("<uuid:pk>/edit/", views.ClientUpdateView.as_view(), name="client_edit"),
    path("<uuid:pk>/edit/networks/", views.ClientNetworksView.as_view(), name="client_edit_networks"),
    path("<uuid:pk>/edit/admin/", views.ClientAdministrativeView.as_view(), name="client_edit_admin"),
    path("<uuid:pk>/briefing/", views.BriefingUpdateView.as_view(), name="client_briefing"),
    path("<uuid:pk>/library/new/", views.AssetCreateView.as_view(), name="client_asset_create"),
    path("<uuid:pk>/campaigns/", campaign_views.ClientCampaignsView.as_view(), name="client_campaigns"),
]
