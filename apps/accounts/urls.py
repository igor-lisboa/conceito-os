from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import mfa_views, views
from .password_reset import RecordedPasswordResetForm

urlpatterns = [
    path("login/", views.ThrottledLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("team/", views.TeamListView.as_view(), name="team_list"),
    path("team/invite/", views.TeamInviteView.as_view(), name="team_invite"),
    path("team/<uuid:pk>/edit/", views.TeamMemberEditView.as_view(), name="team_edit"),
    path("team/<uuid:pk>/profile/", views.TeamMemberProfileView.as_view(), name="team_profile"),
    path("team/<uuid:pk>/remove/", views.TeamRemoveView.as_view(), name="team_remove"),
    path("team/<uuid:pk>/restore/", views.TeamRestoreView.as_view(), name="team_restore"),
    path("team/<uuid:pk>/resend-activation/", views.TeamResendActivationView.as_view(), name="team_resend_activation"),
    path("activate/<str:uidb64>/<str:token>/", views.AccountActivateView.as_view(), name="account_activate"),
    path("team/<uuid:pk>/anonymize/", views.TeamAnonymizeView.as_view(), name="team_anonymize"),
    path("team/<uuid:pk>/data/", views.TeamDataExportView.as_view(), name="team_data_export"),
    path("team/<uuid:pk>/crm-access/", views.TeamCrmAccessView.as_view(), name="team_crm_access"),
    path("account/", views.AccountView.as_view(), name="account"),
    path("account/data/", views.AccountDataExportView.as_view(), name="account_data_export"),
    path("organization/", views.OrganizationSettingsView.as_view(), name="organization_settings"),
    path("organization/switch/", views.OrganizationSwitchView.as_view(), name="organization_switch"),
    path("organizations/new/", views.OrganizationCreateView.as_view(), name="organization_create"),
    path("organizations/", views.OrganizationListView.as_view(), name="organization_list"),
    path("organizations/<uuid:pk>/open/", views.OrganizationOpenView.as_view(), name="organization_open"),
    path("organizations/close/", views.OrganizationCloseView.as_view(), name="organization_close"),
    path("mfa/setup/", mfa_views.MFASetupView.as_view(), name="mfa_setup"),
    path("mfa/verify/", mfa_views.MFAVerifyView.as_view(), name="mfa_verify"),
    # Not under mfa/: the code step must come first (see MFADisableView).
    path("account/two-step/disable/", mfa_views.MFADisableView.as_view(), name="mfa_disable"),
    # Password recovery: the user asks for a link by email, then sets a new password.
    path(
        "password/reset/",
        auth_views.PasswordResetView.as_view(
            form_class=RecordedPasswordResetForm,
            template_name="registration/password_reset_form.html",
            email_template_name="registration/password_reset_email.txt",
            subject_template_name="registration/password_reset_subject.txt",
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password/reset/done/",
        auth_views.PasswordResetDoneView.as_view(template_name="registration/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "password/reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html",
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password/reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(template_name="registration/password_reset_complete.html"),
        name="password_reset_complete",
    ),
]
