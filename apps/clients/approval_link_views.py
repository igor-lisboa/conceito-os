"""The approval link panel's actions on a client record (DLV-040, POR-019, G-09).

One POST per action. The service checks the capability and the rules; the view only picks the action.
A client the person cannot see is 404 (SEC-017), a person without the capability is 403.
"""

from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.core.http import run_action
from apps.portal import links

from .queries import visible_clients


class ClientApprovalLinkView(CapabilityRequiredMixin, View):
    required_capability = Capability.MANAGE_APPROVAL_LINKS
    http_method_names = ["post"]

    def post(self, request, pk):
        client = get_object_or_404(visible_clients(request.membership), pk=pk)
        action = request.POST.get("action", "")
        membership = request.membership
        calls = {
            "create": (lambda: links.create_link(membership, client), gettext("Approval link created.")),
            "regenerate": (
                lambda: links.regenerate_link(membership, client),
                gettext("A new approval link was created. The old one no longer works."),
            ),
            "revoke": (lambda: links.revoke_link(membership, client), gettext("Approval link revoked.")),
        }
        if action in calls:
            call, message = calls[action]
            run_action(request, call, success_message=message)
        # The approvals page creates links too (PRO-055, D-171) and comes back to itself.
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(f"{next_url}#links")
        return redirect(reverse("client_detail", args=[client.pk]))
