"""The client reads and answers the strategy and the visual identity (POR-004, STR-004, BRD-007; D-206)."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.clients.queries import pick, visible_clients
from apps.core.http import action_error
from apps.strategy import versions
from apps.strategy.documents import DOCUMENTS
from apps.strategy.models import VersionState
from apps.strategy.views import reading

TITLES = {"strategy": _("Strategy"), "identity": _("Visual identity")}


class PortalStrategyView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_PORTAL

    def _client(self):
        clients = list(visible_clients(self.request.membership).order_by("name", "pk"))
        asked = self.request.GET.get("client")
        chosen = pick(visible_clients(self.request.membership), asked) if asked else next(iter(clients), None)
        if asked and chosen is None:
            raise Http404("Client not found.")
        return clients, chosen

    def get(self, request, typed=None, status=200):
        clients, client = self._client()
        blocks = []
        for code, document in DOCUMENTS.items() if client else ():
            sent = list(versions.for_client(request.membership, client, document))
            if sent:
                blocks.append({
                    "code": code, "title": TITLES[code], "shown": sent[0], "earlier": sent[1:],
                    "reading": reading(document, sent[0].content), "waiting": sent[0].state == VersionState.SENT,
                    "typed": typed if typed and typed.get("document") == code else {},
                })
        return render(request, "portal/strategy.html", {"clients": clients, "client": client, "blocks": blocks},
                      status=status)

    def post(self, request):
        _clients, client = self._client()
        document = DOCUMENTS.get(request.POST.get("document"))
        if client is None or document is None:
            raise Http404("Version not found.")
        version = pick(versions.for_client(request.membership, client, document), request.POST.get("version"))
        if version is None:
            raise Http404("Version not found.")
        approve = request.POST.get("answer") == "approve"
        error = action_error(lambda: versions.answer(
            request.membership, client, document, version.pk, approve=approve, comment=request.POST.get("comment"),
            direction=request.POST.get("direction")))
        if error:
            messages.error(request, error)
            return self.get(request, typed=request.POST, status=400)
        messages.success(request, gettext("Approved. Thank you!" if approve else "Your request was sent."))
        return redirect(f"{reverse('portal_strategy')}?client={client.pk}")
