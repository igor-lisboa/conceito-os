from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.core.audit import record_event

from . import mfa, throttle
from .middleware import MFA_SESSION_KEY
from .models import MFADevice

MFA_DISABLED = "mfa.disabled"


class CodeForm(forms.Form):
    code = forms.CharField(label=_("Code from your app"), max_length=8, min_length=6)


class DisableMFAForm(forms.Form):
    password = forms.CharField(
        label=_("Current password"), widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )


def _address(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


def mfa_context(user):
    """What the account page needs to show two-step sign-in: the pending secret, or the state.

    A person who has not confirmed yet keeps the same pending secret until they confirm it
    (an unconfirmed secret is never enforced, so reusing it is safe). Once confirmed, the
    secret is not shown again.
    """
    device = MFADevice.objects.filter(user=user).first()
    if device is None:
        device = MFADevice.objects.create(user=user, secret=mfa.new_secret(), confirmed=False)
    uri = mfa.provisioning_uri(device.secret, user.email) if not device.confirmed else None
    return {
        "mfa_device": device,
        "mfa_form": CodeForm(),
        "mfa_disable_form": DisableMFAForm(),
        "mfa_uri": uri,
        "mfa_qr_svg": mfa.provisioning_svg(uri) if uri else None,
    }


class MFASetupView(LoginRequiredMixin, View):
    """Turn on two-step sign-in. The setup itself lives on the account page (AUTH-004)."""

    def get(self, request):
        return redirect("account")

    def post(self, request):
        device = MFADevice.objects.filter(user=request.user).first()
        if device is None:
            return redirect("account")
        form = CodeForm(request.POST)
        if not form.is_valid() or not mfa.verify(device.secret, form.cleaned_data["code"]):
            messages.error(request, gettext("That code is not right. Check the time on your phone and try again."))
            return redirect("account")
        device.confirmed = True
        device.save(update_fields=["confirmed"])
        request.session[MFA_SESSION_KEY] = True
        messages.success(request, gettext("Two-step sign-in is on for your account."))
        return redirect("account")


class MFAVerifyView(LoginRequiredMixin, View):
    """Asked after the password, once per session, when two-step sign-in is on."""

    template_name = "accounts/mfa_verify.html"

    def get(self, request):
        return render(request, self.template_name, {"form": CodeForm()})

    def post(self, request):
        identifier = f"mfa:{request.user.pk}"
        address = _address(request)
        if throttle.is_locked(identifier, address):
            return render(
                request,
                self.template_name,
                {"form": CodeForm(), "locked": True},
                status=429,
            )

        device = MFADevice.objects.filter(user=request.user, confirmed=True).first()
        form = CodeForm(request.POST)
        if device is None:
            return redirect("home")
        if not form.is_valid() or not mfa.verify(device.secret, form.cleaned_data["code"]):
            throttle.record_failure(identifier, address)
            messages.error(request, gettext("That code is not right."))
            return render(request, self.template_name, {"form": CodeForm()}, status=400)

        throttle.clear_failures(identifier)
        request.session[MFA_SESSION_KEY] = True
        target = request.GET.get("next") or request.POST.get("next") or reverse("home")
        if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
            target = reverse("home")
        return redirect(target)


class MFADisableView(LoginRequiredMixin, View):
    """Turn two-step sign-in off (AUTH-028). Needs the current password.

    The URL is not under MFA_EXEMPT_PREFIXES, so the middleware makes the person pass the
    code step first: a stolen password alone cannot switch the second factor off.
    The secret is replaced, so the old one can never be reused.
    """

    http_method_names = ["post"]

    def post(self, request):
        device = MFADevice.objects.filter(user=request.user, confirmed=True).first()
        if device is None:
            messages.error(request, gettext("Two-step sign-in is not on."))
            return redirect("account")
        form = DisableMFAForm(request.POST)
        if not form.is_valid() or not request.user.check_password(form.cleaned_data["password"]):
            messages.error(request, gettext("That password is not right."))
            return redirect("account")

        device.confirmed = False
        device.secret = mfa.new_secret()
        device.save(update_fields=["confirmed", "secret"])
        membership = request.membership
        if membership is not None:
            record_event(
                organization=membership.organization, actor=request.user,
                action=MFA_DISABLED, entity=device, metadata={},
            )
        messages.success(request, gettext("Two-step sign-in is off."))
        return redirect("account")
