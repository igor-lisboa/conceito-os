from django.urls import path

from . import document_views, views

urlpatterns = [
    path("leads/", views.LeadBoardView.as_view(), name="lead_board"),
    path("leads/new/", views.LeadCreateView.as_view(), name="lead_create"),
    path("leads/<uuid:pk>/", views.LeadDetailView.as_view(), name="lead_detail"),
    path("leads/<uuid:pk>/edit/", views.LeadUpdateView.as_view(), name="lead_edit"),
    path("leads/<uuid:pk>/stage/", views.LeadStageView.as_view(), name="lead_stage"),
    path("leads/<uuid:pk>/convert/", views.LeadConvertView.as_view(), name="lead_convert"),
    path("leads/<uuid:pk>/draft/", views.LeadDraftView.as_view(), name="lead_draft"),
    path("leads/outcomes/<str:stage>/<str:month>/", views.LeadOutcomeMonthView.as_view(), name="lead_outcome_month"),
    path("leads/<uuid:pk>/anonymize/", views.LeadAnonymizeView.as_view(), name="lead_anonymize"),
    path("leads/<uuid:pk>/data/", views.LeadDataExportView.as_view(), name="lead_data_export"),
    path("proposals/", views.ProposalListView.as_view(), name="proposal_list"),
    path("proposals/new/", views.ProposalCreateView.as_view(), name="proposal_create"),
    path("proposals/<uuid:pk>/", document_views.ProposalDetailView.as_view(), name="proposal_detail"),
    path("proposals/<uuid:pk>/documents/", document_views.DocumentStartView.as_view(), name="proposal_document_start"),
    path("documents/<uuid:pk>/", document_views.DocumentView.as_view(), name="proposal_document"),
    path("documents/<uuid:pk>/print/", document_views.DocumentPrintView.as_view(), name="proposal_document_print"),
    path("documents/<uuid:pk>/sent/", document_views.DocumentSentView.as_view(), name="proposal_document_sent"),
    path("documents/<uuid:pk>/answer/", document_views.DocumentAnswerView.as_view(), name="proposal_document_answer"),
    path("templates/", document_views.TemplateListView.as_view(), name="document_template_list"),
    path("templates/new/", document_views.TemplateEditView.as_view(), name="document_template_create"),
    path("templates/<uuid:pk>/", document_views.TemplateEditView.as_view(), name="document_template"),
    path("templates/<uuid:pk>/review/", document_views.TemplateReviewView.as_view(), name="document_template_review"),
    path("templates/<uuid:pk>/delete/", document_views.TemplateDeleteView.as_view(), name="document_template_delete"),
    path("proposals/<uuid:pk>/status/", views.ProposalStatusView.as_view(), name="proposal_status"),
]
