from django.urls import path

from . import approval_link_views, campaign_views, chat_views, views

urlpatterns = [
    path("", views.ClientListView.as_view(), name="client_list"),
    path("new/", views.ClientCreateView.as_view(), name="client_create"),
    path("<uuid:pk>/", views.ClientDetailView.as_view(), name="client_detail"),
    path("<uuid:pk>/edit/", views.ClientUpdateView.as_view(), name="client_edit"),
    path("<uuid:pk>/edit/networks/", views.ClientNetworksView.as_view(), name="client_edit_networks"),
    path("<uuid:pk>/edit/admin/", views.ClientAdministrativeView.as_view(), name="client_edit_admin"),
    path("<uuid:pk>/briefing/", views.BriefingRedirectView.as_view(), name="client_briefing"),
    path("xray/", views.BrandXrayView.as_view(), name="brand_xray"),
    path("xray/items/new/", views.XrayItemAddView.as_view(), name="xray_item_add"),
    path("xray/items/<uuid:pk>/cycle/", views.XrayItemCycleView.as_view(), name="xray_item_cycle"),
    path("xray/items/<uuid:pk>/delete/", views.XrayItemDeleteView.as_view(), name="xray_item_delete"),
    path("<uuid:pk>/library/new/", views.AssetCreateView.as_view(), name="client_asset_create"),
    path("<uuid:pk>/campaigns/", campaign_views.ClientCampaignsView.as_view(), name="client_campaigns"),
    path("<uuid:pk>/chat/", chat_views.ClientChatView.as_view(), name="client_chat"),
    path("<uuid:pk>/chat/thread/", chat_views.ClientChatThreadView.as_view(), name="client_chat_thread"),
    path("<uuid:pk>/chat/<uuid:message_pk>/edit/", chat_views.ClientChatEditView.as_view(), name="client_chat_edit"),
    path("<uuid:pk>/chat/<uuid:message_pk>/delete/", chat_views.ClientChatDeleteView.as_view(),
         name="client_chat_delete"),
    path("<uuid:pk>/approval-link/", approval_link_views.ClientApprovalLinkView.as_view(), name="client_approval_link"),
]
