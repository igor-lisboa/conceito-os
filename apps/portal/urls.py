from django.urls import path

from . import briefing, sections, strategy, views

urlpatterns = [
    path("", views.PortalListView.as_view(), name="portal_list"),
    path("<uuid:pk>/", views.PortalDetailView.as_view(), name="portal_detail"),
    path("<uuid:pk>/comment/", views.PortalCommentView.as_view(), name="portal_comment"),
    path("<uuid:pk>/chat/thread/", views.PortalChatThreadView.as_view(), name="portal_chat_thread"),
    path("clients/<uuid:pk>/chat/", views.PortalGeneralCommentView.as_view(), name="portal_general_comment"),
    path("clients/<uuid:pk>/chat/thread/", views.PortalGeneralChatThreadView.as_view(),
         name="portal_general_chat_thread"),
    path("clients/<uuid:pk>/chat/<uuid:message_pk>/edit/", views.PortalGeneralEditView.as_view(),
         name="portal_general_edit"),
    path("clients/<uuid:pk>/chat/<uuid:message_pk>/delete/", views.PortalGeneralDeleteView.as_view(),
         name="portal_general_delete"),
    path("<uuid:pk>/chat/<uuid:comment_pk>/edit/", views.PortalChatEditView.as_view(), name="portal_chat_edit"),
    path("<uuid:pk>/chat/<uuid:comment_pk>/delete/", views.PortalChatDeleteView.as_view(), name="portal_chat_delete"),
    path("<uuid:pk>/approval-progress/", views.PortalApprovalProgressView.as_view(), name="portal_approval_progress"),
    path("seen/", views.PortalSeenView.as_view(), name="portal_seen"),
    path("<uuid:pk>/review-decision/", views.PortalReviewDecisionView.as_view(), name="portal_review_decision"),
    path("<uuid:pk>/review-undo/", views.PortalReviewUndoView.as_view(), name="portal_review_undo"),
    path("calendar/", sections.PortalCalendarView.as_view(), name="portal_calendar"),
    path("results/", sections.PortalResultsView.as_view(), name="portal_results"),
    path("files/", sections.PortalFilesView.as_view(), name="portal_files"),
    path("briefing/", briefing.PortalBriefingView.as_view(), name="portal_briefing"),
    path("strategy/", strategy.PortalStrategyView.as_view(), name="portal_strategy"),
    path("documents/<uuid:pk>/", sections.PortalDocumentView.as_view(), name="portal_document"),
    path("contact/", sections.PortalContactView.as_view(), name="portal_contact"),
]
