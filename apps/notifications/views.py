from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext
from django.views import View
from django.views.generic import ListView

from apps.accounts.roles import Role

from .adapters import CLIENT_KINDS
from .context_processors import visible_notifications
from .models import KIND_LABELS, KIND_MESSAGES, Notification, NotificationPreference


class NotificationListView(LoginRequiredMixin, ListView):
    template_name = "notifications/list.html"
    context_object_name = "notifications"
    paginate_by = 50

    def get_queryset(self):
        return visible_notifications(self.request.user)


class NotificationOpenView(LoginRequiredMixin, View):
    """Mark one notification as read and go to the item it talks about."""

    def get(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return redirect(notification.url)


class NotificationReadAllView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        Notification.objects.filter(recipient=request.user, read_at__isnull=True).update(read_at=timezone.now())
        return redirect("notification_list")


class NotificationSettingsView(LoginRequiredMixin, View):
    """Choose, per kind of notification, whether it shows in the inbox and whether it is emailed (NTF-005, PROPOSAL).

    Client people see only the kinds that reach them. Both switches default to on.
    """

    template_name = "notifications/settings.html"

    def _kinds(self, request):
        membership = getattr(request, "membership", None)
        if membership is not None and membership.role == Role.CLIENT.value:
            return [kind for kind in KIND_MESSAGES if kind in CLIENT_KINDS]
        return [kind for kind in KIND_MESSAGES if kind not in CLIENT_KINDS]

    def _render(self, request, status=200):
        saved = {
            pref.kind: pref
            for pref in NotificationPreference.objects.filter(user=request.user)
        }
        rows = []
        for kind in self._kinds(request):
            pref = saved.get(kind)
            rows.append({
                "kind": kind,
                "label": KIND_LABELS[kind],
                "inbox": pref.inbox_enabled if pref else True,
                "email": pref.email_enabled if pref else True,
            })
        return render(request, self.template_name, {"rows": rows}, status=status)

    def get(self, request):
        return self._render(request)

    def post(self, request):
        for kind in self._kinds(request):
            NotificationPreference.objects.update_or_create(
                user=request.user,
                kind=kind,
                defaults={
                    "inbox_enabled": bool(request.POST.get(f"inbox_{kind}")),
                    "email_enabled": bool(request.POST.get(f"email_{kind}")),
                },
            )
        messages.success(request, gettext("Settings saved."))
        return redirect("notification_settings")
