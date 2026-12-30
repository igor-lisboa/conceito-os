from django.urls import path

from . import views

urlpatterns = [
    path("", views.EmailListView.as_view(), name="email_list"),
    path("<uuid:pk>/", views.EmailDetailView.as_view(), name="email_detail"),
    path("<uuid:pk>/resend/", views.EmailResendView.as_view(), name="email_resend"),
]
