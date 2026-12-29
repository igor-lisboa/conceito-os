"""The team's side of a client's general chat (POR-024, DLV-045). Only the clients the person can see (SEC-017)."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.core.breadcrumbs import crumbs
from apps.core.chat import deleted_view
from apps.core.http import run_action
from apps.portal.general_chat import (
    add_general_message,
    delete_general_message,
    general_messages,
    mark_general_messages,
    update_general_message,
)
from apps.portal.models import ClientChatMessage

from .queries import visible_clients


def _client(request, pk):
    return get_object_or_404(visible_clients(request.membership), pk=pk)


class ClientChatView(CapabilityRequiredMixin, View):
    """The general chat with a client: the team and the client's people write in the same thread."""

    required_capability = Capability.ACCESS_INTERNAL

    def get(self, request, pk):
        client = _client(request, pk)
        deleted = deleted_view(request, ClientChatMessage.all_objects.filter(client=client))
        thread = mark_general_messages(
            general_messages(client, with_deleted=deleted["showing_deleted"]), request.user, "team"
        )
        breadcrumbs = crumbs(
            (_("Clients"), reverse("client_list")),
            (client.name, reverse("client_detail", args=[client.pk])),
            (_("Chat"), None),
        )
        return render(
            request,
            "clients/client_chat.html",
            {"client": client, "thread_messages": thread, "breadcrumbs": breadcrumbs, **deleted},
        )

    def post(self, request, pk):
        client = _client(request, pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            add_general_message(client, body, author=request.user)
            messages.success(request, gettext("Message sent."))
        return redirect(reverse("client_chat", args=[client.pk]))


class ClientChatThreadView(CapabilityRequiredMixin, View):
    """The general chat as a fragment, read every few seconds (DLV-046, POR-026)."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["get"]

    def get(self, request, pk):
        client = _client(request, pk)
        showing = deleted_view(request, ClientChatMessage.all_objects.filter(client=client))["showing_deleted"]
        thread = mark_general_messages(general_messages(client, with_deleted=showing), request.user, "team")
        return render(request, "components/chat_thread.html", {"thread_messages": thread})


def _own_message(request, pk, message_pk):
    client = _client(request, pk)
    message = get_object_or_404(ClientChatMessage, pk=message_pk, client=client)
    if message.author_id != request.user.pk:
        raise PermissionDenied
    return client, message


class ClientChatEditView(CapabilityRequiredMixin, View):
    """The author edits their own message in the team's chat page (POR-024). POST only."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk, message_pk):
        client, message = _own_message(request, pk, message_pk)
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 2000:
            messages.error(request, gettext("Write a comment of up to 2000 characters."))
        else:
            run_action(request, lambda: update_general_message(message, body), "Message updated.")
        return redirect(reverse("client_chat", args=[client.pk]))


class ClientChatDeleteView(CapabilityRequiredMixin, View):
    """The author removes their own message in the team's chat page (POR-024). POST only."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk, message_pk):
        client, message = _own_message(request, pk, message_pk)
        delete_general_message(message)
        messages.success(request, gettext("Comment removed."))
        return redirect(reverse("client_chat", args=[client.pk]))
