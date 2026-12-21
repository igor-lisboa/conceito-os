from django.contrib import admin
from django.urls import include, path

from apps.accounts.views import set_website_language
from apps.portal.link_views import (
    LinkChatThreadView,
    LinkChatView,
    LinkDecideView,
    LinkGeneralChatThreadView,
    LinkGeneralChatView,
    LinkReviewView,
)
from apps.production.approvals_page import ApprovalsView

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
    path("review/<str:token>/decide/<uuid:pk>/", LinkDecideView.as_view(), name="approval_link_decide"),
    path("review/<str:token>/chat/<uuid:pk>/", LinkChatView.as_view(), name="approval_link_chat"),
    path("review/<str:token>/chat/<uuid:pk>/thread/", LinkChatThreadView.as_view(),
         name="approval_link_chat_thread"),
    path("review/<str:token>/general-chat/<uuid:pk>/", LinkGeneralChatView.as_view(),
         name="approval_link_general_chat"),
    path("review/<str:token>/general-chat/<uuid:pk>/thread/", LinkGeneralChatThreadView.as_view(),
         name="approval_link_general_chat_thread"),
    path("notifications/", include("apps.notifications.urls")),
    path("crm/", include("apps.crm.urls")),
    path("onboarding/", include("apps.onboarding.urls")),
    path("finance/", include("apps.finance.urls")),
    path("reports/", include("apps.reports.urls")),
    path("tasks/", include("apps.tasks.urls")),
    path("", include("apps.core.urls")),
]
