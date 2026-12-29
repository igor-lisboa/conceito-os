
from urllib.parse import urlencode

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.formats import date_format
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import CreateView, ListView, UpdateView

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.models import Membership
from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role
from apps.boosts.models import Boost
from apps.clients.models import XrayActionItem
from apps.clients.queries import visible_clients
from apps.core.actors import actor_for
from apps.core.breadcrumbs import crumbs
from apps.core.exceptions import NotFound
from apps.core.pagination import LIST_PAGE_SIZE
from apps.crm.models import Lead
from apps.production.planning import AGENCY_TASKS
from apps.production.queries import visible_content

from .models import Task, TaskTag
from .notify import notify_task_assigned
from .queries import deleted_tasks, visible_tasks
from .services import delete_task, restore_task

User = get_user_model()

# What a task can be made from. The person never picks these on the form (D-167): the page the task is created
# from fills them in, and the server checks them again.
LINK_FIELDS = ("content", "boost", "xray_item", "lead")


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = [
            "title", "client", "owner", "due_date", "deadline", "content", "boost", "xray_item", "lead", "tag", "notes",
        ]
        labels = {
            "title": _("Task"),
            "client": _("Client"),
            "owner": _("Person"),
            "due_date": _("Expected date"),
            "deadline": _("Deadline"),
            "content": _("Post"),
            "boost": _("Boost"),
            "xray_item": _("X-ray action"),
            "lead": _("Lead"),
            "tag": _("Tag"),
            "notes": _("Notes"),
        }
        help_texts = {
            "due_date": _("The day the work is planned to be done."),
            "deadline": _("Optional. The last day it can be done. It cannot be before the expected date."),
        }
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}),
            "deadline": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, membership, **kwargs):
        super().__init__(*args, **kwargs)
        # The boost and the X-ray action must belong to the client the person can see (D-134, UXC-58, UXC-45).
        clients = visible_clients(membership)
        self.fields["boost"].required = False
        self.fields["boost"].queryset = Boost.objects.filter(organization=membership.organization, client__in=clients)
        self.fields["xray_item"].required = False
        self.fields["xray_item"].queryset = XrayActionItem.objects.filter(
            organization=membership.organization, xray__client__in=clients
        )
        self.fields["deadline"].required = False
        self.fields["content"].required = False
        # UXC-15, D-131: only people with CRM access can link a lead; others do not see the field.
        if has_capability(membership, Capability.MANAGE_CRM):
            self.fields["lead"].required = False
            self.fields["lead"].queryset = Lead.objects.filter(organization=membership.organization)
        else:
            del self.fields["lead"]
        self.fields["content"].queryset = visible_content(actor_for(membership))
        # A task needs a date (CAL-021); a task without one is only an old task (CAL-028).
        self.fields["due_date"].required = True
        self.fields["client"].required = False
        self.fields["client"].queryset = visible_clients(membership)
        self.fields["client"].empty_label = _("No client")
        # No person is allowed (CAL-022): the field may be cleared.
        self.fields["owner"].required = False
        self.fields["owner"].empty_label = _("No one yet")
        self.fields["tag"].required = False
        self.fields["tag"].choices = [("", _("No tag"))] + list(TaskTag.choices)
        internal = Membership.objects.filter(organization=membership.organization).exclude(role=Role.CLIENT.value)
        self.fields["owner"].queryset = User.objects.filter(memberships__in=internal).distinct()
        self._hide_links()

    def _hide_links(self):
        """The links travel as hidden fields; a linked task also hides its client, which the link decides (D-167)."""
        self.linked_items = []
        for name in LINK_FIELDS:
            if name not in self.fields:
                continue
            self.fields[name].widget = forms.HiddenInput()
            item = self._linked(name)
            if item is not None:
                self.linked_items.append((self.fields[name].label, _link_text(name, item)))
        if "lead" not in self.fields and self.instance.lead_id:
            self.linked_items.append((_("Lead"), _link_text("lead", self.instance.lead)))
        if self.linked_items:
            self.fields["client"].widget = forms.HiddenInput()
            client = self._linked("client")
            if client is not None:
                self.linked_items.insert(0, (_("Client"), client.name))

    def _linked(self, name):
        """The record a link field points at now, or None. Only records this person may use."""
        value = self[name].value()
        if not value:
            return None
        try:
            return self.fields[name].queryset.filter(pk=value).first()
        except (ValidationError, ValueError):
            return None

    def clean(self):
        cleaned = super().clean()
        expected, deadline = cleaned.get("due_date"), cleaned.get("deadline")
        if expected and deadline and deadline < expected:
            self.add_error("deadline", _("The deadline cannot be before the expected date."))
        linked = {
            "content": lambda c: c.client_id,
            "boost": lambda b: b.client_id,
            "xray_item": lambda x: x.xray.client_id,
        }
        client = cleaned.get("client")
        if client is None and not self.errors.get("client"):
            # A task made from a post, a boost or an X-ray action belongs to that client (D-167).
            owner_ids = {client_of(cleaned[field]) for field, client_of in linked.items() if cleaned.get(field)}
            if len(owner_ids) == 1:
                client = self.fields["client"].queryset.filter(pk=owner_ids.pop()).first()
                cleaned["client"] = client
        for field, client_of in linked.items():
            item = cleaned.get(field)
            if item and (client is None or client_of(item) != client.pk):
                self.add_error(field, _("This must belong to the client of the task."))
        return cleaned


def _link_text(name, item):
    if name == "lead":
        return gettext("Anonymized lead") if item.is_anonymized else item.name
    if name == "xray_item":
        return item.text
    if name == "boost":
        return item.theme or date_format(item.date, "SHORT_DATE_FORMAT")
    return item.title


def _back_url(request, linked):
    """Where a new task came from: the post, boost, X-ray or lead page, or the agenda (D-167)."""
    if linked.get("content"):
        return reverse("content_detail", args=[linked["content"].pk])
    if linked.get("boost") and has_capability(request.membership, Capability.MANAGE_BOOSTS):
        return reverse("boosts_edit", args=[linked["boost"].pk])
    if linked.get("xray_item"):
        return f"{reverse('brand_xray')}?client={linked['xray_item'].xray.client_id}"
    if linked.get("lead"):
        return reverse("lead_detail", args=[linked["lead"].pk])
    return reverse("content_calendar")


class TaskListView(CapabilityRequiredMixin, View):
    """The old Agenda page (D-133, Igor 2026-12-23): the Agenda is the calendar now, so this sends people there.

    The links that used `mine=1` keep working: it becomes the person filter with the signed-in person.
    """

    required_capability = Capability.ACCESS_INTERNAL

    def get(self, request):
        params = request.GET.copy()
        if params.pop("mine", None) == ["1"] or params.get("mine") == "1":
            params.pop("mine", None)
            params["assignee"] = str(request.user.pk)
        target = reverse("content_calendar")
        return redirect(f"{target}?{params.urlencode()}" if params else target)


class TaskCreateView(CapabilityRequiredMixin, CreateView):
    required_capability = Capability.EDIT_CONTENT
    template_name = "tasks/task_form.html"
    form_class = TaskForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("Agenda"), reverse("content_calendar")), (_("New task"), None))
        form = context["form"]
        context["back_url"] = _back_url(
            self.request, {name: form._linked(name) for name in LINK_FIELDS if name in form.fields}
        )
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["membership"] = self.request.membership
        return kwargs

    def get_initial(self):
        # The person defaults to whoever creates the task (CAL-022). A link from a post, an X-ray action
        # or a boost prefills its client and link (UXC-45, UXC-58, UXC-62); the form checks them again.
        initial = {**super().get_initial(), "owner": self.request.user}
        for name in ("client", *LINK_FIELDS):
            if self.request.GET.get(name):
                initial[name] = self.request.GET[name]
        return initial

    def form_valid(self, form):
        form.instance.organization = self.request.membership.organization
        form.instance.created_by = self.request.user
        messages.success(self.request, gettext("Task added."))
        response = super().form_valid(form)
        notify_task_assigned(self.object, self.request.user)
        return response

    def get_success_url(self):
        links = {name: getattr(self.object, name) for name in LINK_FIELDS}
        if any(links.values()):
            return _back_url(self.request, links)
        # The agenda opens on the task just made: its client (or the agency's own tasks) and its month.
        query = {
            "client": self.object.client_id or AGENCY_TASKS,
            "month": self.object.due_date.strftime("%Y-%m"),
        }
        return f"{reverse('content_calendar')}?{urlencode(query)}"


class TaskUpdateView(CapabilityRequiredMixin, UpdateView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("Agenda"), reverse("content_calendar")), (self.object.title, None))
        return context

    """Edit a task (CAL-021). Only tasks the person can see; another organization's task is 404."""

    required_capability = Capability.EDIT_CONTENT
    template_name = "tasks/task_form.html"
    form_class = TaskForm
    success_url = reverse_lazy("content_calendar")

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
        if task.is_canceled:
            messages.error(request, gettext("A canceled task cannot be changed."))
        else:
            task.mark_done(done=not task.is_done)
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(next_url)
        return redirect(reverse("content_calendar"))


class TaskDeleteView(CapabilityRequiredMixin, View):
    """Delete a task: a soft delete, kept for owners and managers to restore (D-137, answer 13A)."""

    required_capability = Capability.EDIT_CONTENT
    http_method_names = ["post"]

    def post(self, request, pk):
        try:
            delete_task(request.membership, pk)
        except NotFound:
            raise Http404("Not found.") from None
        messages.success(request, gettext("Task deleted. Owners and managers can restore it."))
        return redirect(reverse("content_calendar"))


class DeletedTaskListView(CapabilityRequiredMixin, ListView):
    """The Deleted page for tasks: owners and managers only (D-137, Claude's call: APPROVE_INTERNAL)."""

    required_capability = Capability.APPROVE_INTERNAL
    template_name = "tasks/deleted_tasks.html"
    context_object_name = "tasks"
    paginate_by = LIST_PAGE_SIZE

    def get_queryset(self):
        return deleted_tasks(self.request.membership).select_related("client", "owner", "deleted_by").order_by(
            "-deleted_at", "-id"
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["breadcrumbs"] = crumbs((_("Agenda"), reverse("content_calendar")), (_("Deleted tasks"), None))
        return context


class TaskRestoreView(CapabilityRequiredMixin, View):
    """Make a deleted task live again. Its canceled state, if any, stays (D-137)."""

    required_capability = Capability.APPROVE_INTERNAL
    http_method_names = ["post"]

    def post(self, request, pk):
        try:
            restore_task(request.membership, pk)
        except NotFound:
            raise Http404("Not found.") from None
        messages.success(request, gettext("Task restored."))
        return redirect(reverse("task_deleted"))
