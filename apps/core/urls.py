from django.urls import path

from .design_guide import DesignGuideView
from .views import AuditLogView, ContactView, HomeView, LandingView

urlpatterns = [
    path("", LandingView.as_view(), name="landing"),
    path("contact/", ContactView.as_view(), name="contact"),
    path("dashboard/", HomeView.as_view(), name="home"),
    path("design/", DesignGuideView.as_view(), name="design_guide"),
    path("audit/", AuditLogView.as_view(), name="audit_log"),
]
