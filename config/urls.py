from django.contrib import admin
from django.urls import include, path

from apps.accounts.views import set_website_language

urlpatterns = [
    path("admin/", admin.site.urls),
    # The one language control. Also sets the email language of a signed-in person (NTF-010).
    path("i18n/setlang/", set_website_language, name="website_language"),
    path("i18n/", include("django.conf.urls.i18n")),  # the JavaScript catalog
    path("accounts/", include("apps.accounts.urls")),
    path("clients/", include("apps.clients.urls")),
    path("content/", include("apps.production.urls")),
    path("portal/", include("apps.portal.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("crm/", include("apps.crm.urls")),
    path("reports/", include("apps.reports.urls")),
    path("tasks/", include("apps.tasks.urls")),
    path("", include("apps.core.urls")),
]
