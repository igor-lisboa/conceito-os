from urllib.parse import urlsplit

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import Resolver404, resolve
from django.utils import timezone
from django.utils.translation import gettext
from django.views import View
from django.views.generic import ListView

from apps.core.actors import actor_for

from .adapters import kinds_for
from .context_processors import visible_notifications
from .models import KIND_LABELS, Notification, NotificationPreference


class NotificationListView(LoginRequiredMixin, ListView):
    template_name = "notifications/list.html"
    context_object_name = "notifications"
    paginate_by = 50

    def get_queryset(self):
        return visible_notifications(self.request.user)


def _post_is_gone(request, notification):
    """The post was deleted, or this person can no longer open it: the list says so, instead of "page not found"."""
    from apps.production.queries import client_posts, visible_content  # production imports this app

    membership = getattr(request, "membership", None)
    readers = {"content_detail": visible_content, "portal_detail": client_posts}
    try:
        page = resolve(urlsplit(notification.url).path)
    except Resolver404:
        return False
    if membership is None or page.url_name not in readers:
        return False
    return not readers[page.url_name](actor_for(membership)).filter(pk=page.kwargs["pk"]).exists()


class NotificationOpenView(LoginRequiredMixin, View):
    """Mark one notification as read and go to the item it talks about."""

    def get(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        if _post_is_gone(request, notification):
            messages.info(request, gettext("This post is not available."))
            return redirect("notification_list")
        return redirect(notification.url)


class NotificationReadAllView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        Notification.objects.filter(recipient=request.user, read_at__isnull=True).update(read_at=timezone.now())
        return redirect("notification_list")


class NotificationSettingsView(LoginRequiredMixin, View):
    """Choose, per kind of notification, whether it shows in the inbox and whether it is emailed (NTF-005, PROPOSAL).

    Each role sees only the kinds that can reach it. Both switches default to on.
    """

    template_name = "notifications/settings.html"

    def _kinds(self, request):
        membership = getattr(request, "membership", None)
        return kinds_for(membership.role if membership is not None else None)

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
