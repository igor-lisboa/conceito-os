"""The Deleted page for posts and the restore action (D-137, answer 13A).

Owners and managers only (APPROVE_INTERNAL, Claude's call). The list follows the client wall: a manager sees the
deleted posts of the clients they can see. Restoring writes an audit event.
"""

from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import ListView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.core.actors import actor_for
from apps.core.breadcrumbs import crumbs
from apps.core.http import run_action

from .composition import build_content_service
from .domain.policy import Scope
from .models import ContentItem


def deleted_content(actor):
    """Deleted posts this actor may see (D-137). Live posts are never in this list."""
    return Scope.of(actor).filter_queryset(
        ContentItem.all_objects.filter(deleted_at__isnull=False).select_related("client", "deleted_by")
    )


class DeletedContentListView(CapabilityRequiredMixin, ListView):
    required_capability = Capability.APPROVE_INTERNAL
    template_name = "production/deleted_content.html"
    context_object_name = "items"

    def get_queryset(self):
        return deleted_content(actor_for(self.request.membership)).order_by("-deleted_at", "-id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("Content"), reverse("content_list")), (_("Deleted posts"), None))
        return context


class ContentRestoreView(CapabilityRequiredMixin, View):
    required_capability = Capability.APPROVE_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        restored = run_action(
            request,
            lambda: build_content_service().restore(actor_for(request.membership), pk),
            success_message="Post restored. Its canceled tasks stay canceled.",
        )
        if restored:
            return redirect("content_detail", pk=pk)
        return redirect("content_deleted")
