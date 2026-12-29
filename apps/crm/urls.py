from django.urls import path

from . import views

urlpatterns = [
    path("leads/", views.LeadBoardView.as_view(), name="lead_board"),
    path("leads/new/", views.LeadCreateView.as_view(), name="lead_create"),
    path("leads/<uuid:pk>/", views.LeadDetailView.as_view(), name="lead_detail"),
    path("leads/<uuid:pk>/edit/", views.LeadUpdateView.as_view(), name="lead_edit"),
    path("leads/<uuid:pk>/stage/", views.LeadStageView.as_view(), name="lead_stage"),
    path("leads/<uuid:pk>/convert/", views.LeadConvertView.as_view(), name="lead_convert"),
    path("leads/outcomes/<str:stage>/<str:month>/", views.LeadOutcomeMonthView.as_view(), name="lead_outcome_month"),
    path("leads/<uuid:pk>/anonymize/", views.LeadAnonymizeView.as_view(), name="lead_anonymize"),
    path("leads/<uuid:pk>/data/", views.LeadDataExportView.as_view(), name="lead_data_export"),
    path("proposals/", views.ProposalListView.as_view(), name="proposal_list"),
    path("proposals/new/", views.ProposalCreateView.as_view(), name="proposal_create"),
    path("proposals/<uuid:pk>/status/", views.ProposalStatusView.as_view(), name="proposal_status"),
]
