"""Owner's column settings for the board (DLV-031, PRO-028 to PRO-031)."""

from django.shortcuts import redirect, render
from django.urls import reverse
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.core.http import run_action

from . import board_settings as settings_service
from .models import BoardColumn


class BoardSettingsView(CapabilityRequiredMixin, View):
    """The column list with its rules. Owner only (PRO-028)."""

    required_capability = Capability.EDIT_BOARD_COLUMNS
    template_name = "production/board_settings.html"

    def get(self, request, *args, **kwargs):
        columns = settings_service.active_columns(request.membership.organization_id)
        removed = BoardColumn.objects.filter(
            organization=request.membership.organization, archived_at__isnull=False,
        ).order_by("archived_at")
        for column in [*columns, *removed]:
            column.shown_name = settings_service.column_label(column)
        return render(request, self.template_name, {"columns": columns, "removed": removed})


class BoardColumnActionView(CapabilityRequiredMixin, View):
    """One POST per action; the service checks the rules and the owner's capability."""

    required_capability = Capability.EDIT_BOARD_COLUMNS
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        action = request.POST.get("action", "")
        membership = request.membership
        column_id = request.POST.get("column", "")
        name = request.POST.get("name", "")
        calls = {
            "add": lambda: settings_service.add_column(membership, name),
            "rename": lambda: settings_service.rename_column(membership, column_id, name),
            "up": lambda: settings_service.move_column(membership, column_id, "up"),
            "down": lambda: settings_service.move_column(membership, column_id, "down"),
            "remove": lambda: settings_service.remove_column(membership, column_id),
            "restore": lambda: settings_service.restore_standard_columns(membership),
        }
        if action in calls:
            run_action(request, calls[action], success_message="Board updated.")
        return redirect(reverse("board_settings"))
