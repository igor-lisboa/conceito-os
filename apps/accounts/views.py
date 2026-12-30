import uuid

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import FormView, ListView, TemplateView, UpdateView
from django.views.i18n import set_language

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability, has_capability
from apps.core.breadcrumbs import crumbs
from apps.core.data_export import export_member_data, export_own_data
from apps.core.exceptions import DomainError
from apps.core.http import client_address, json_download, run_action, translated_message
from apps.core.pagination import LIST_PAGE_SIZE
from apps.core.timezones import zone_choices

from . import activation, emails, mfa_views, team, throttle
from .admin_view import (
    ADMIN_ORGANIZATION_SESSION_KEY,
    close_company,
    is_platform_admin,
    open_company,
    open_company_id,
)
from .company_settings import save_finance_settings
from .forms import (
    AccountPasswordForm,
    AccountProfileForm,
    EmailAuthenticationForm,
    InviteMemberForm,
    MembershipProfileForm,
    OrganizationCreateForm,
    OrganizationForm,
    TeamMemberForm,
)
from .middleware import ACTIVE_MEMBERSHIP_SESSION_KEY
from .models import EMAIL_LANGUAGE_CHOICES, Membership, Organization, User
from .roles import Role


def member_crumbs(membership, current=None):
    """The trail of a team member's page: Team, then the person (their profile), then the page (SCR-001)."""
    name = membership.user.get_full_name() or membership.user.username
    trail = [(_("Team"), reverse("team_list")), (name, reverse("team_profile", args=[membership.pk]))]
    return crumbs(*trail, (current, None)) if current else crumbs(trail[0], (name, None))


class ThrottledLoginView(auth_views.LoginView):
    """The sign-in page, with a limit on failed attempts (SEC-008).

    Someone who is already signed in is sent on to the dashboard, not shown the form again.
    """

    template_name = "accounts/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        identifier = request.POST.get("username", "").strip().lower()
        address = _client_address(request)
        if throttle.is_locked(identifier, address):
            form = self.get_form()
            form.add_error(None, gettext("Too many failed attempts. Try again in 15 minutes."))
            return self.render_to_response(self.get_context_data(form=form), status=429)

        response = super().post(request, *args, **kwargs)
        if request.user.is_authenticated:
            throttle.clear_failures(identifier)
        else:
            throttle.record_failure(identifier, address)
        return response


def _client_address(request):
    return client_address(request)


# D-125: when the activation email cannot be sent, the owner gets the link once, on the team page.
FALLBACK_LINK_SESSION_KEY = "team_activation_fallback"


def _deliver_invitation(request, target):
    """Send the activation email now. On failure, tell the owner and keep the link for one display only."""
    if team.send_invitation(request.membership, target):
        messages.success(request, gettext("Activation email sent."))
        return True
    messages.error(
        request,
        gettext("The email could not be sent. Copy the activation link below and send it to the person yourself."),
    )
    request.session[FALLBACK_LINK_SESSION_KEY] = {
        "email": target.user.email,
        "link": activation.activation_link(target.user),
    }
    return False


class TeamListView(CapabilityRequiredMixin, ListView):
    required_capability = Capability.MANAGE_TEAM
    template_name = "accounts/team_list.html"
    context_object_name = "members"
    paginate_by = LIST_PAGE_SIZE  # Igor, 2026-12-28: a big team pages through its people.

    def get_queryset(self):
        return (
            Membership.objects.filter(organization=self.request.membership.organization)
            .select_related("user")
            .prefetch_related("client_accesses__client")
            .order_by("user__first_name", "user__email", "pk")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Popped, so the link is shown once and is not kept after this page.
        context["activation_fallback"] = self.request.session.pop(FALLBACK_LINK_SESSION_KEY, None)
        # People whose access was removed (soft deleted): listed so an owner can restore or
        # anonymize them (D-124, DAT-011).
        removed = (
            Membership.all_objects.filter(
                organization=self.request.membership.organization, deleted_at__isnull=False
            )
            .select_related("user")
            .order_by("-deleted_at")
        )
        context["removed_members"] = [
            (member, member.user.email.endswith("@" + team.ANONYMOUS_DOMAIN)) for member in removed
        ]
        return context


class TeamInviteView(CapabilityRequiredMixin, FormView):
    required_capability = Capability.MANAGE_TEAM
    template_name = "accounts/team_invite.html"
    form_class = InviteMemberForm
    success_url = reverse_lazy("team_list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("Team"), reverse("team_list")), (_("Invite"), None))
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def form_valid(self, form):
        data = form.cleaned_data
        invited = {}
        created = run_action(
            self.request,
            lambda: invited.update(
                membership=team.invite_member(
                    self.request.membership,
                    email=data["email"],
                    role=data["role"],
                    client_ids=[client.pk for client in data["clients"]],
                    crm_access=data["crm_access"],
                )
            ),
        )
        if not created:
            return self.form_invalid(form)
        _deliver_invitation(self.request, invited["membership"])
        return super().form_valid(form)


class TeamMemberEditView(CapabilityRequiredMixin, FormView):
    """Owner action: change one person's role, CRM access and the clients they can see."""

    required_capability = Capability.MANAGE_TEAM
    template_name = "accounts/team_member_form.html"
    form_class = TeamMemberForm
    success_url = reverse_lazy("team_list")

    def _load(self):
        # After the capability check (in the mixin): people without MANAGE_TEAM get 403, not 404.
        self.target = get_object_or_404(
            Membership, pk=self.kwargs["pk"], organization=self.request.membership.organization
        )

    def get(self, request, *args, **kwargs):
        self._load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self._load()
        return super().post(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        kwargs["target"] = self.target
        return kwargs

    def get_context_data(self, **kwargs):
        crumb = member_crumbs(self.target, _("Edit"))
        return super().get_context_data(target=self.target, breadcrumbs=crumb, **kwargs)

    def form_valid(self, form):
        data = form.cleaned_data
        saved = run_action(
            self.request,
            lambda: team.update_member(
                self.request.membership,
                self.target,
                role=data["role"],
                client_ids=[client.pk for client in data["clients"]],
                crm_access=data["crm_access"],
            ),
            success_message="Person updated.",
        )
        return super().form_valid(form) if saved else self.form_invalid(form)


class TeamMemberProfileView(CapabilityRequiredMixin, FormView):
    """Owner action: edit another person's profile in this company (AUTH-039).

    The person edits their own profile on the account page.
    """

    required_capability = Capability.MANAGE_TEAM
    template_name = "accounts/team_member_profile.html"
    form_class = MembershipProfileForm
    success_url = reverse_lazy("team_list")

    def _load(self):
        # After the capability check: people without MANAGE_TEAM get 403, not 404.
        self.target = get_object_or_404(
            Membership, pk=self.kwargs["pk"], organization=self.request.membership.organization
        )

    def get(self, request, *args, **kwargs):
        self._load()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self._load()
        return super().post(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.target
        kwargs["is_team"] = self.target.role != Role.CLIENT
        return kwargs

    def get_context_data(self, **kwargs):
        crumb = member_crumbs(self.target)
        return super().get_context_data(target=self.target, breadcrumbs=crumb, **kwargs)

    def form_valid(self, form):
        form.save()
        messages.success(self.request, gettext("Profile saved."))
        return super().form_valid(form)


class TeamResendActivationView(CapabilityRequiredMixin, View):
    """Owner action: send the activation link again (AUTH-034)."""

    required_capability = Capability.MANAGE_TEAM

    def post(self, request, pk):
        target = get_object_or_404(Membership, pk=pk, organization=request.membership.organization)
        try:
            team.resend_activation(request.membership, target)
        except DomainError as error:
            messages.error(request, gettext(str(error)))
        else:
            _deliver_invitation(request, target)
        return redirect("team_list")


class AccountActivateView(View):
    """The person sets their own password from the emailed link (D-80, AUTH-033, AUTH-035).

    An invalid, expired or used link gets a plain page; it never says whether the account exists.
    """

    template_name = "accounts/activate.html"
    invalid_template_name = "accounts/activate_invalid.html"

    def _user(self, uidb64, token):
        return activation.user_for_link(uidb64, token)

    def get(self, request, uidb64, token):
        user = self._user(uidb64, token)
        if user is None:
            return render(request, self.invalid_template_name, status=400)
        return render(request, self.template_name, {"form": SetPasswordForm(user)})

    def post(self, request, uidb64, token):
        user = self._user(uidb64, token)
        if user is None:
            return render(request, self.invalid_template_name, status=400)
        form = SetPasswordForm(user, request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form}, status=400)
        form.save()
        emails.send_welcome_email(user)  # the welcome follows the activation (AUTH-035)
        messages.success(request, gettext("Your password is set. Sign in with your email."))
        return redirect("login")


class TeamRemoveView(CapabilityRequiredMixin, View):
    required_capability = Capability.MANAGE_TEAM
    http_method_names = ["post"]

    def post(self, request, pk):
        target = get_object_or_404(Membership, pk=pk, organization=request.membership.organization)
        run_action(
            request,
            lambda: team.remove_member(request.membership, target),
            success_message="Access removed.",
        )
        return redirect("team_list")


class TeamRestoreView(CapabilityRequiredMixin, View):
    """Owner action: give a removed person their access back (D-124)."""

    required_capability = Capability.MANAGE_TEAM
    http_method_names = ["post"]

    def post(self, request, pk):
        # Removed people are soft deleted, so the lookup must include them.
        target = get_object_or_404(Membership.all_objects, pk=pk, organization=request.membership.organization)
        run_action(
            request,
            lambda: team.restore_member(request.membership, target),
            success_message="Access restored.",
        )
        return redirect("team_list")


class TeamCrmAccessView(CapabilityRequiredMixin, View):
    """Owner action: allow or stop one person's CRM access (D-16)."""

    required_capability = Capability.MANAGE_TEAM
    http_method_names = ["post"]

    def post(self, request, pk):
        target = get_object_or_404(Membership, pk=pk, organization=request.membership.organization)
        allowed = request.POST.get("allowed") == "1"
        run_action(
            request,
            lambda: team.set_crm_access(request.membership, target, allowed=allowed),
            success_message="CRM access updated.",
        )
        return redirect("team_list")


class TeamAnonymizeView(CapabilityRequiredMixin, View):
    """Owner action: replace a removed person's personal data with an anonymous marker (D-17)."""

    required_capability = Capability.MANAGE_TEAM
    http_method_names = ["post"]

    def post(self, request, pk):
        target = get_object_or_404(
            Membership.all_objects, pk=pk, organization=request.membership.organization, deleted_at__isnull=False
        )
        run_action(
            request,
            lambda: team.anonymize_member(request.membership, target),
            success_message="Personal data anonymized.",
        )
        return redirect("team_list")


class TeamDataExportView(CapabilityRequiredMixin, View):
    """Owner action: a copy of one person's data, to answer that person's request (SEC-009, D-101).

    POST, because every export is written to the audit trail. A removed person can be exported too.
    """

    required_capability = Capability.MANAGE_TEAM
    http_method_names = ["post"]

    def post(self, request, pk):
        target = get_object_or_404(Membership.all_objects, pk=pk, organization=request.membership.organization)
        return json_download(export_member_data(request.membership, target), "personal-data.json")


class AccountDataExportView(LoginRequiredMixin, View):
    """Each person's copy of their own data in the current company (SEC-009, D-101). Client people included."""

    http_method_names = ["post"]

    def post(self, request):
        return json_download(export_own_data(request.user, request.membership), "my-data.json")


class AccountView(LoginRequiredMixin, View):
    """Each person's own settings: name, email, password and two-step sign-in (AUTH-004).

    One page, three sections. Each form posts with a `section` field so a bad form only
    shows its own errors. The email language is not set here: it follows the website
    language (NTF-010, see set_website_language).
    """

    template_name = "accounts/account.html"

    def get(self, request):
        return self._render(request, profile=AccountProfileForm(instance=request.user))

    def post(self, request):
        if request.POST.get("section") == "password":
            return self._change_password(request)
        if request.POST.get("section") == "membership":
            return self._change_membership(request)
        return self._change_profile(request)

    def _change_membership(self, request):
        """The person's profile in the current company (AUTH-037, AUTH-038): job title, birthday, phone, notes."""
        if request.membership is None:
            raise PermissionDenied
        membership = Membership.objects.get(pk=request.membership.pk)  # a fresh copy, as in _change_profile
        form = MembershipProfileForm(request.POST, instance=membership, is_team=membership.role != Role.CLIENT)
        if not form.is_valid():
            return self._render(request, membership=form, status=400)
        form.save()
        messages.success(request, gettext("Profile saved."))
        return redirect("account")

    def _change_profile(self, request):
        user = User.objects.get(pk=request.user.pk)  # a fresh copy: a failed form must not touch request.user
        form = AccountProfileForm(request.POST, instance=user)
        if not form.is_valid():
            return self._render(request, profile=form, status=400)
        previous_email = form.initial_email
        user = form.save(commit=False)
        if user.username == previous_email:
            user.username = user.email  # accounts created by invitation use the email as username
        user.save()
        messages.success(request, gettext("Settings saved."))
        return redirect("account")

    def _change_password(self, request):
        form = AccountPasswordForm(request.user, request.POST)
        if not form.is_valid():
            return self._render(request, profile=AccountProfileForm(instance=request.user), password=form, status=400)
        user = form.save()
        update_session_auth_hash(request, user)  # keep this browser signed in; other sessions end
        messages.success(request, gettext("Password changed."))
        return redirect("account")

    def _render(self, request, status=200, **forms):
        language = request.user.get_language_display() if request.user.language else gettext("Portuguese (default)")
        membership = request.membership
        membership_form = forms.get("membership")
        if membership_form is None and membership is not None:
            membership_form = MembershipProfileForm(instance=membership, is_team=membership.role != Role.CLIENT)
        context = {
            "membership_form": membership_form,
            "profile": forms.get("profile"),
            "password": forms.get("password") or AccountPasswordForm(request.user),
            "email_language": language,
            **mfa_views.mfa_context(request.user),
        }
        return render(request, self.template_name, context, status=status)


class OrganizationCreateView(LoginRequiredMixin, FormView):
    """Platform administrators only: create a company and name its first owner (D-47, option A)."""

    template_name = "accounts/organization_create.html"
    form_class = OrganizationCreateForm
    success_url = reverse_lazy("organization_create")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_superuser:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        data = form.cleaned_data
        created = run_action(
            self.request,
            lambda: team.create_organization(
                self.request.user,
                name=data["name"],
                timezone_name=data["timezone"],
                owner_name=data["owner_name"],
                owner_email=data["owner_email"],
            ),
            success_message="Company created. Its owner has been invited by email.",
        )
        return super().form_valid(form) if created else self.form_invalid(form)


class OrganizationListView(LoginRequiredMixin, TemplateView):
    """Platform administrators only: every company, with the one open now (D-49)."""

    template_name = "accounts/organization_list.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not is_platform_admin(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        open_id = open_company_id(self.request)
        # Counts and dates only, never the company's content (AUTH-031, SEC-010).
        from apps.core.platform_overview import company_usage

        zones = dict(zone_choices())
        context["overview"] = [
            {"organization": organization, "usage": company_usage(organization),
             "zone": zones.get(organization.timezone, organization.timezone)}
            for organization in Organization.objects.order_by("name")
        ]
        context["open_organization_id"] = str(open_id) if open_id else ""
        return context


class OrganizationOpenView(LoginRequiredMixin, View):
    """Open a company for the platform administrator (D-49). Audited (SEC-010)."""

    http_method_names = ["post"]

    def post(self, request, pk):
        organization = open_company(request.user, pk)  # raises Forbidden for anyone else
        if organization is None:
            raise Http404
        request.session[ADMIN_ORGANIZATION_SESSION_KEY] = str(organization.pk)
        messages.success(
            request, gettext("Now viewing %(name)s as platform administrator.") % {"name": organization.name}
        )
        return redirect("home")


class OrganizationCloseView(LoginRequiredMixin, View):
    """Leave the company view and go back to the company list (D-49). Audited (SEC-010)."""

    http_method_names = ["post"]

    def post(self, request):
        organization_id = open_company_id(request)
        if organization_id:
            organization = Organization.objects.filter(pk=organization_id).first()
            if organization is not None:
                close_company(request.user, organization)
            request.session.pop(ADMIN_ORGANIZATION_SESSION_KEY, None)
        return redirect("organization_list")


class OrganizationSettingsView(CapabilityRequiredMixin, UpdateView):
    required_capability = Capability.MANAGE_TEAM
    template_name = "accounts/organization_settings.html"
    form_class = OrganizationForm
    success_url = reverse_lazy("organization_settings")

    def get_object(self, queryset=None):
        return self.request.membership.organization

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["can_finance"] = has_capability(self.request.membership, Capability.MANAGE_FINANCE)
        return kwargs

    def form_valid(self, form):
        if form.can_finance:
            try:
                save_finance_settings(
                    self.request.membership,
                    form.cleaned_data["currencies"],
                    form.cleaned_data["business_day_countries"],
                )
            except DomainError as error:
                form.add_error(None, translated_message(error))
                return self.form_invalid(form)
        messages.success(self.request, gettext("Settings saved."))
        return super().form_valid(form)


@require_POST
def set_website_language(request):
    """The one language control. Choosing a language sets the website language and, for a
    signed-in person, the language of their emails too (NTF-010): there is no second choice."""
    code = request.POST.get("language", "")
    response = set_language(request)
    if request.user.is_authenticated and code in dict(EMAIL_LANGUAGE_CHOICES):
        User.objects.filter(pk=request.user.pk).update(language=code)
    return response


class OrganizationSwitchView(LoginRequiredMixin, View):
    """Work in another organization the person belongs to (AUTH-013).

    Only the person's own memberships can be chosen. Any other id answers 404, so a
    membership of another person or organization is never revealed (SEC-017).
    """

    http_method_names = ["post"]

    def post(self, request):
        try:
            membership_id = uuid.UUID(request.POST.get("membership", ""))
        except ValueError:
            raise Http404 from None
        membership = get_object_or_404(
            Membership.objects.select_related("organization"), pk=membership_id, user=request.user
        )
        request.session[ACTIVE_MEMBERSHIP_SESSION_KEY] = str(membership.pk)
        messages.success(request, gettext("Now working in %(name)s.") % {"name": membership.organization.name})
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect("home")
