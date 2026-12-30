"""Pages of the proposal and contract texts (DLV-204). The rules are in documents.py."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.dateparse import parse_date
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.core.breadcrumbs import crumbs
from apps.core.exceptions import NotFound
from apps.core.http import action_error, run_action
from apps.core.timezones import company_today

from . import documents


def _date(raw):
    try:
        return parse_date(raw or "")
    except ValueError:
        return None


def _fields(kind, sections):
    return [{"key": key, "label": label, "text": sections.get(key, "")} for key, label in documents.SECTIONS[kind]]


def _given(request, kind):
    return {key: request.POST.get(key, "") for key, _label in documents.SECTIONS[kind]}


class CrmView(CapabilityRequiredMixin, View):
    required_capability = Capability.MANAGE_CRM

    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except NotFound:
            raise Http404("Not found.") from None


class ProposalDetailView(CrmView):
    def get(self, request, pk):
        proposal = documents.proposal_of(request.membership, pk)
        rows = list(documents.documents_of(request.membership, proposal))
        labels = {documents.PROPOSAL: _("Proposal text"), documents.CONTRACT: _("Contract")}
        blocks = []
        for kind in documents.allowed_kinds(request.membership):
            versions = [row for row in rows if row.kind == kind]
            blocks.append({
                "kind": kind,
                "label": labels[kind],
                "versions": versions,
                "has_draft": bool(versions) and versions[0].is_draft,
                "templates": documents.templates(request.membership, kind),
            })
        return render(request, "crm/proposal_detail.html", {
            "proposal": proposal, "client": documents.client_of(proposal), "blocks": blocks,
            "breadcrumbs": crumbs((_("CRM"), reverse("lead_board")), (_("Proposals"), reverse("proposal_list")),
                                  (proposal.title, None)),
        })


class DocumentStartView(CrmView):
    http_method_names = ["post"]

    def post(self, request, pk):
        proposal = documents.proposal_of(request.membership, pk)
        made = []

        def start():
            chosen = request.POST.get("template")
            template = documents.template_of(request.membership, chosen) if chosen else None
            made.append(documents.start_version(request.membership, proposal, request.POST.get("kind", ""), template))

        if run_action(request, start):
            return redirect("proposal_document", made[0].pk)
        return redirect("proposal_detail", proposal.pk)


class DocumentView(CrmView):
    """One version: the editor while it is a draft, then what was sent and answered."""

    def get(self, request, pk):
        document = documents.document_of(request.membership, pk)
        return self._page(request, document, document.sections)

    def post(self, request, pk):
        document = documents.document_of(request.membership, pk)
        given = _given(request, document.kind)
        error = action_error(lambda: documents.save_draft(request.membership, document, given))
        if error:
            messages.error(request, error)
            return self._page(request, document, given)
        messages.success(request, gettext("Text saved."))
        return redirect("proposal_document", document.pk)

    def _page(self, request, document, sections):
        proposal = document.proposal
        return render(request, "crm/document.html", {
            "document": document, "proposal": proposal, "fields": _fields(document.kind, sections),
            "sections": documents.sections_to_read(document),
            "missing": documents.open_placeholders(document), "today": company_today(request.membership.organization),
            "client": documents.client_of(proposal),
            "breadcrumbs": crumbs((_("Proposals"), reverse("proposal_list")),
                                  (proposal.title, reverse("proposal_detail", args=[proposal.pk])),
                                  (document.get_kind_display(), None)),
        })


class DocumentSentView(CrmView):
    http_method_names = ["post"]

    def post(self, request, pk):
        document = documents.document_of(request.membership, pk)
        run_action(request, lambda: documents.record_sent(
            request.membership, document, _date(request.POST.get("on")), in_portal=request.POST.get("in_portal") == "1",
        ), success_message="Recorded as sent.")
        return redirect("proposal_document", document.pk)


class DocumentAnswerView(CrmView):
    http_method_names = ["post"]

    def post(self, request, pk):
        document = documents.document_of(request.membership, pk)
        run_action(request, lambda: documents.record_answer(
            request.membership, document, accepted=request.POST.get("answer") == "accepted",
            name=request.POST.get("name"), on=_date(request.POST.get("on")), signed_url=request.POST.get("signed_url"),
        ), success_message="Answer recorded.")
        return redirect("proposal_document", document.pk)


def print_page(request, document, back):
    return render(request, "crm/document_print.html", {
        "document": document, "proposal": document.proposal, "client": documents.client_of(document.proposal),
        "sections": documents.sections_to_read(document), "back": back,
    })


class DocumentPrintView(CrmView):
    def get(self, request, pk):
        document = documents.document_of(request.membership, pk)
        return print_page(request, document, reverse("proposal_document", args=[document.pk]))


class TemplateListView(CrmView):
    def get(self, request):
        labels = {documents.PROPOSAL: _("Proposal templates"), documents.CONTRACT: _("Contract templates")}
        blocks = [
            {"kind": kind, "label": labels[kind], "templates": documents.templates(request.membership, kind)}
            for kind in documents.allowed_kinds(request.membership)
        ]
        return render(request, "crm/template_list.html", {
            "blocks": blocks,
            "breadcrumbs": crumbs((_("Proposals"), reverse("proposal_list")), (_("Templates"), None)),
        })


class TemplateEditView(CrmView):
    """A new template (`?kind=`) or an existing one."""

    def _template(self, request, pk):
        return documents.template_of(request.membership, pk) if pk else None

    def _kind(self, request, template):
        if template:
            return template.kind
        kind = request.GET.get("kind", documents.PROPOSAL)
        return kind if kind in documents.allowed_kinds(request.membership) else documents.PROPOSAL

    def get(self, request, pk=None):
        template = self._template(request, pk)
        kind = self._kind(request, template)
        return self._page(request, template, kind, template.name if template else "",
                          template.sections if template else {})

    def post(self, request, pk=None):
        template = self._template(request, pk)
        kind = self._kind(request, template)
        name, given = request.POST.get("name", ""), _given(request, kind)
        saved = []
        error = action_error(
            lambda: saved.append(documents.save_template(request.membership, kind, name, given, template)))
        if error:
            messages.error(request, error)
            return self._page(request, template, kind, name, given)
        messages.success(request, gettext("Template saved."))
        return redirect("document_template", saved[0].pk)

    def _page(self, request, template, kind, name, sections):
        return render(request, "crm/template_form.html", {
            "template": template, "kind": kind, "name": name, "fields": _fields(kind, sections),
            "placeholders": [(f"{{{key}}}", label) for key, label in documents.PLACEHOLDERS],
            "today": company_today(request.membership.organization),
            "breadcrumbs": crumbs((_("Proposals"), reverse("proposal_list")),
                                  (_("Templates"), reverse("document_template_list")),
                                  (template.name if template else _("New template"), None)),
        })


class TemplateReviewView(CrmView):
    http_method_names = ["post"]

    def post(self, request, pk):
        template = documents.template_of(request.membership, pk)
        run_action(request, lambda: documents.record_review(
            request.membership, template, request.POST.get("reviewer"), _date(request.POST.get("on")),
        ), success_message="Review recorded.")
        return redirect("document_template", template.pk)


class TemplateDeleteView(CrmView):
    http_method_names = ["post"]

    def post(self, request, pk):
        template = documents.template_of(request.membership, pk)
        run_action(request, lambda: documents.delete_template(request.membership, template),
                   success_message="Template deleted.")
        return redirect("document_template_list")
