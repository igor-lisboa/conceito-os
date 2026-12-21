from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.models import Membership
from apps.accounts.permissions import Capability
from apps.accounts.roles import Role
from apps.clients.queries import visible_clients
from apps.core.timezones import company_today

from . import agenda
from .models import Task, TaskTag
from .notify import notify_task_assigned
from .queries import visible_tasks

User = get_user_model()


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title", "client", "owner", "due_date", "tag", "notes"]
        labels = {
            "title": _("Task"),
            "client": _("Client"),
            "owner": _("Person"),
            "due_date": _("Date"),
            "tag": _("Tag"),
            "notes": _("Notes"),
        }
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        # A task needs a date (CAL-021); a task without one is only an old task (CAL-028).
        self.fields["due_date"].required = True
        self.fields["client"].required = False
        self.fields["client"].queryset = visible_clients(membership)
        # No person is allowed (CAL-022): the field may be cleared.
        self.fields["owner"].required = False
        self.fields["tag"].required = False
        self.fields["tag"].choices = [("", _("No tag"))] + list(TaskTag.choices)
        internal = Membership.objects.filter(organization=membership.organization).exclude(role=Role.CLIENT.value)
        self.fields["owner"].queryset = User.objects.filter(memberships__in=internal).distinct()


class TaskListView(CapabilityRequiredMixin, ListView):
    """The team agenda (CAL-024 to CAL-030): people by days, or a month, filtered by person and client."""

    required_capability = Capability.ACCESS_INTERNAL
    template_name = "tasks/task_list.html"
    context_object_name = "tasks"

    def get_queryset(self):
        membership = self.request.membership
        data = self.request.GET.copy()
        if data.get("mine"):
            data["owner"] = str(self.request.user.pk)
        self.filters = agenda.AgendaFilterForm(data or None, membership=membership)
        queryset = agenda.apply_filters(
            visible_tasks(membership).select_related("client", "owner"), self.filters
        )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET
        membership = self.request.membership
        today = company_today(membership.organization)
        view = query.get("view") if query.get("view") in agenda.VIEWS else "people"
        first = agenda.month_start(query.get("month", "")) or today.replace(day=1)
        days = agenda.month_days(first)
        tasks = list(context["tasks"])
        in_month = [task for task in tasks if task.due_date and days[0] <= task.due_date <= days[-1]]
        by_day = {}
        for task in in_month:
            by_day.setdefault(task.due_date, []).append(task)
        for day_tasks in by_day.values():
            day_tasks.sort(key=lambda task: (task.is_done, task.id))

        chosen = self.filters.chosen_owner()
        mine = bool(query.get("mine"))
        previous = agenda.shift_month(first, -1).strftime("%Y-%m")
        following = agenda.shift_month(first, 1).strftime("%Y-%m")
        hidden = [("view", view), ("month", first.strftime("%Y-%m"))]
        context.update(
            {
                "mine": mine,
                "filters": self.filters,
                "view": view,
                "view_options": [
                    {"key": key, "label": label, "url": self.url(view=key, month=first.strftime("%Y-%m")),
                     "current": key == view}
                    for key, label in (("people", _("By person")), ("month", _("Month")))
                ],
                "month": first,
                "days": [{"date": day, "tasks": by_day.get(day, []), "is_today": day == today} for day in days],
                "rows": agenda.people_rows(agenda.internal_people(membership), in_month, days, chosen),
                "weeks": [
                    [{"date": day, "tasks": by_day.get(day, []), "in_month": day.month == first.month,
                      "is_today": day == today} for day in week]
                    for week in agenda.month_weeks(first)
                ],
                "undated": [task for task in tasks if task.due_date is None],
                "month_count": len(in_month),
                "today_date": today,
                "weekday_names": [gettext(name) for name in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]],
                "tag_legend": agenda.tag_legend(),
                "previous_url": self.url(month=previous),
                "next_url": self.url(month=following),
                "today_url": self.url(month=today.strftime("%Y-%m")),
                "clear_url": "?" + urlencode(hidden),
                "hidden_params": hidden,
                "next_path": self.request.get_full_path(),
            }
        )
        return context

    def url(self, **changes):
        """The agenda URL with the current filters kept (CAL-026); the view and month come from changes."""
        query = self.request.GET.copy()
        query.pop("mine", None)
        for name, value in changes.items():
            query[name] = value
        return "?" + query.urlencode()


class TaskCreateView(CapabilityRequiredMixin, CreateView):
    required_capability = Capability.EDIT_CONTENT
    template_name = "tasks/task_form.html"
    form_class = TaskForm
    success_url = reverse_lazy("task_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def get_initial(self):
        # The person defaults to whoever creates the task (CAL-022).
        return {**super().get_initial(), "owner": self.request.user}

    def form_valid(self, form):
        form.instance.organization = self.request.membership.organization
        form.instance.created_by = self.request.user
        messages.success(self.request, gettext("Task added."))
        response = super().form_valid(form)
        notify_task_assigned(self.object, self.request.user)
        return response


class TaskUpdateView(CapabilityRequiredMixin, UpdateView):
    """Edit a task (CAL-021). Only tasks the person can see; another organization's task is 404."""

    required_capability = Capability.EDIT_CONTENT
    template_name = "tasks/task_form.html"
    form_class = TaskForm
    success_url = reverse_lazy("task_list")

    def get_queryset(self):
        return visible_tasks(self.request.membership)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, gettext("Task saved."))
        return super().form_valid(form)


class TaskToggleView(CapabilityRequiredMixin, View):
    """The done tick (CAL-027). Returns to the page the tick came from, when that is this site."""

    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        task = get_object_or_404(visible_tasks(request.membership), pk=pk)
        task.mark_done(done=not task.is_done)
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(next_url)
        return redirect(reverse("task_list"))
