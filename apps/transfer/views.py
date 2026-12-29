"""The transfer API (DTR-009 to DTR-011). For machines: JSON in English, no session, no page.

Off unless the environment turns it on. While it is off, every address answers like one that does not exist.
"""

import hmac
import json
import logging

from django.conf import settings
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.http import Http404, JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from apps.accounts.models import Organization
from apps.clients.models import Client
from apps.core.db_routing import primary_only
from apps.core.http import client_address

from .errors import TransferRefused
from .exporting import export_page, summary
from .importing import import_page

logger = logging.getLogger(__name__)
MIN_TOKEN_LENGTH = 32


def transfer_organization():
    """The one organization the environment opened for transfers, or None when transfers are off or badly set up."""
    if not settings.DATA_TRANSFER_ENABLED or len(settings.DATA_TRANSFER_TOKEN) < MIN_TOKEN_LENGTH:
        return None
    try:
        return Organization.objects.filter(pk=settings.DATA_TRANSFER_ORGANIZATION).first()
    except ValidationError:
        return None


# No CSRF check: there is no session or cookie to abuse, the access is the token in the header.
@method_decorator(csrf_exempt, name="dispatch")
class TransferView(View):
    def dispatch(self, request, *args, **kwargs):
        with primary_only():  # a replica that lags would leave rows behind
            self.organization = transfer_organization()
            if self.organization is None:
                raise Http404
            response = self._answer(request, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response

    def _answer(self, request, *args, **kwargs):
        sent = request.headers.get("Authorization", "")
        if not hmac.compare_digest(sent.encode(), f"Bearer {settings.DATA_TRANSFER_TOKEN}".encode()):
            logger.warning("Refused data transfer from %s", client_address(request) or "unknown address")
            return JsonResponse({"error": "Wrong or missing token."}, status=401)
        try:
            return super().dispatch(request, *args, **kwargs)
        except TransferRefused as refusal:
            return JsonResponse({"error": str(refusal)}, status=409)

    def client_or_404(self, pk):
        client = Client.objects.filter(organization=self.organization, pk=pk).first()
        if client is None:
            raise Http404
        return client


class TransferClientListView(TransferView):
    def get(self, request):
        clients = Client.objects.filter(organization=self.organization).order_by("name")
        return JsonResponse({"clients": [
            {"id": str(client.pk), "name": client.name, "archived": client.archived_at is not None}
            for client in clients
        ]})


class TransferSummaryView(TransferView):
    def get(self, request, pk):
        return JsonResponse(summary(self.client_or_404(pk)))


class TransferExportView(TransferView):
    def get(self, request, pk):
        return JsonResponse(export_page(self.client_or_404(pk), request.GET.get("cursor", "")))


class TransferImportView(TransferView):
    def post(self, request):
        try:
            page = json.loads(request.body)
        except RequestDataTooBig:
            return JsonResponse({"error": "The page is too big."}, status=413)
        except ValueError:
            return JsonResponse({"error": "The page is not JSON."}, status=400)
        return JsonResponse(import_page(self.organization, page, replace=request.GET.get("existing") == "replace"))
