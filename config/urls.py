from django.contrib import admin
from django.urls import include, path

from apps.accounts.views import set_website_language
from apps.emails.views import EmailImageView
from apps.portal.link_views import (
    LinkChatThreadView,
    LinkChatView,
    LinkCommentDeleteView,
    LinkCommentEditView,
    LinkDecideView,
    LinkGeneralChatThreadView,
    LinkGeneralChatView,
    LinkGeneralDeleteView,
    LinkGeneralEditView,
    LinkReviewView,
    LinkSeenView,
)
from apps.production.approvals_page import ApprovalsView
from apps.strategy.views import SeasonalDatesView

urlpatterns = [
    path("admin/", admin.site.urls),
    # The one language control. Also sets the email language of a signed-in person (NTF-010).
    path("i18n/setlang/", set_website_language, name="website_language"),
    path("i18n/", include("django.conf.urls.i18n")),  # the JavaScript catalog
    path("accounts/", include("apps.accounts.urls")),
    path("clients/", include("apps.clients.urls")),
    path("content/", include("apps.production.urls")),
    path("approvals/", ApprovalsView.as_view(), name="team_approvals"),
    path("portal/", include("apps.portal.urls")),
    # The approval link page: no sign-in, the token is the access (POR-018, DLV-041).
    path("review/<str:token>/", LinkReviewView.as_view(), name="approval_link_page"),
    path("review/<str:token>/seen/", LinkSeenView.as_view(), name="approval_link_seen"),
    path("review/<str:token>/decide/<uuid:pk>/", LinkDecideView.as_view(), name="approval_link_decide"),
    path("review/<str:token>/chat/<uuid:pk>/", LinkChatView.as_view(), name="approval_link_chat"),
    path("review/<str:token>/chat/<uuid:pk>/thread/", LinkChatThreadView.as_view(),
         name="approval_link_chat_thread"),
    path("review/<str:token>/general-chat/<uuid:pk>/", LinkGeneralChatView.as_view(),
         name="approval_link_general_chat"),
    path("review/<str:token>/general-chat/<uuid:pk>/thread/", LinkGeneralChatThreadView.as_view(),
         name="approval_link_general_chat_thread"),
    # A link visitor's own messages only (DLV-044, D-118).
    path("review/<str:token>/comment/<uuid:pk>/edit/", LinkCommentEditView.as_view(),
         name="approval_link_comment_edit"),
    path("review/<str:token>/comment/<uuid:pk>/delete/", LinkCommentDeleteView.as_view(),
         name="approval_link_comment_delete"),
    path("review/<str:token>/general-message/<uuid:pk>/edit/", LinkGeneralEditView.as_view(),
         name="approval_link_general_edit"),
    path("review/<str:token>/general-message/<uuid:pk>/delete/", LinkGeneralDeleteView.as_view(),
         name="approval_link_general_delete"),
    path("emails/", include("apps.emails.urls")),  # the platform administrator only (NTF-020)
    path("mail/<uuid:pk>/v.png", EmailImageView.as_view(), name="email_image"),  # inside each email (NTF-021)
    path("notifications/", include("apps.notifications.urls")),
    path("crm/", include("apps.crm.urls")),
    path("onboarding/", include("apps.onboarding.urls")),
    path("seasonal/", SeasonalDatesView.as_view(), name="seasonal_dates"),
    path("finance/", include("apps.finance.urls")),
    path("hours/", include("apps.finance.hours_urls")),
    path("boosts/", include("apps.boosts.urls")),
    path("reports/", include("apps.reports.urls")),
    path("tasks/", include("apps.tasks.urls")),
    path("api/transfer/", include("apps.transfer.urls")),  # machines only, off by default (DTR-009)
    path("", include("apps.core.urls")),
]
