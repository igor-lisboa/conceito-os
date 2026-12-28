from django.urls import path

from . import board_views, deleted, planning, views

urlpatterns = [
    path("", views.ContentListView.as_view(), name="content_list"),
    path("new/", views.ContentCreateView.as_view(), name="content_create"),
    path("calendar/", planning.ContentCalendarView.as_view(), name="content_calendar"),
    path("board/", planning.ContentBoardView.as_view(), name="content_board"),
    path("settings/board/", board_views.BoardSettingsView.as_view(), name="board_settings"),
    path("settings/board/columns/", board_views.BoardColumnActionView.as_view(), name="board_column_action"),
    path("deleted/", deleted.DeletedContentListView.as_view(), name="content_deleted"),
    path("deleted/<uuid:pk>/restore/", deleted.ContentRestoreView.as_view(), name="content_restore"),
    path("<uuid:pk>/", views.ContentDetailView.as_view(), name="content_detail"),
    path("<uuid:pk>/approval-progress/", views.ContentApprovalProgressView.as_view(), name="content_approval_progress"),
    path("<uuid:pk>/version/", views.ContentVersionView.as_view(), name="content_version"),
    path("<uuid:pk>/edit/", views.ContentEditView.as_view(), name="content_edit"),
    path("<uuid:pk>/compare/", views.ContentCompareView.as_view(), name="content_compare"),
    path("<uuid:pk>/action/<str:action>/", views.ContentActionView.as_view(), name="content_action"),
    path("<uuid:pk>/move/", views.ContentMoveView.as_view(), name="content_move"),
    path("<uuid:pk>/approve-by-hand/", views.ContentManualApprovalView.as_view(), name="content_manual_approval"),
    path("<uuid:pk>/planned-date/", views.ContentRescheduleView.as_view(), name="content_reschedule"),
    path("<uuid:pk>/comment/", views.ContentCommentView.as_view(), name="content_comment"),
    path("<uuid:pk>/chat/", views.ContentChatView.as_view(), name="content_chat"),
    path("<uuid:pk>/chat/thread/", views.ContentChatThreadView.as_view(), name="content_chat_thread"),
    path("<uuid:pk>/comment/<uuid:comment_pk>/edit/", views.ContentCommentEditView.as_view(),
         name="content_comment_edit"),
    path("<uuid:pk>/comment/<uuid:comment_pk>/delete/", views.ContentCommentDeleteView.as_view(),
         name="content_comment_delete"),
    path("<uuid:pk>/duplicate/", planning.ContentDuplicateView.as_view(), name="content_duplicate"),
    path("<uuid:pk>/delete/", planning.ContentDeleteView.as_view(), name="content_delete"),
]
