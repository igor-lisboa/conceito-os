"""The briefing page of the portal (POR-004, ONB-020). The rules are in apps/onboarding/briefing.py."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.clients.queries import pick, visible_clients
from apps.core.exceptions import DomainError
from apps.onboarding import briefing as service
from apps.onboarding.briefing_questions import MANY, QUESTIONS, SECTIONS, is_asked
from apps.onboarding.models import Briefing


class PortalBriefingView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_PORTAL
    template_name = "portal/briefing.html"

    def _clients(self):
        """The person's brands and the chosen one: the first, unless the address names another."""
        clients = list(visible_clients(self.request.membership).order_by("name", "pk"))
        asked = self.request.GET.get("client")
        chosen = pick(visible_clients(self.request.membership), asked) if asked else next(iter(clients), None)
        if asked and chosen is None:
            raise Http404("Client not found.")
        return clients, chosen

    def get(self, request):
        clients, client = self._clients()
        saved = Briefing.objects.filter(client=client).first() if client else None
        return self._page(clients, client, saved, saved.answers if saved else {}, saved.revision if saved else 0)

    def post(self, request):
        clients, client = self._clients()
        if client is None:
            raise Http404("Client not found.")
        given = {
            question.key: request.POST.getlist(question.key) if question.kind == MANY
            else request.POST.get(question.key, "")
            for question in QUESTIONS
        }
        revision = request.POST.get("revision", "0")
        sending = request.POST.get("action") == "send"
        try:
            (service.send if sending else service.save_draft)(request.membership, client, given, revision)
        except service.MissingAnswers as error:
            saved = Briefing.objects.get(client=client)
            messages.error(request, gettext(str(error)))
            return self._page(clients, client, saved, saved.answers, saved.revision, open_questions=error.keys)
        except DomainError as error:
            messages.error(request, gettext(str(error)))
            # What was typed stays on the page. The revision too: a second try must not overwrite the other person.
            saved = Briefing.objects.filter(client=client).first()
            return self._page(clients, client, saved, given, revision)
        messages.success(request, gettext("Briefing sent." if sending else "Draft saved."))
        return redirect(f"{reverse('portal_briefing')}?client={client.pk}")

    def _page(self, clients, client, saved, answers, revision, open_questions=()):
        sections = [
            {
                "key": key,
                "label": label,
                "questions": [
                    {
                        "question": question,
                        "value": answers.get(question.key, ""),
                        "asked": is_asked(question, answers),
                        "opens_with": " ".join(question.needs[1]) if question.needs else "",
                        "is_open": question.key in open_questions,
                    }
                    for question in questions
                ],
            }
            for key, label, questions in SECTIONS
        ]
        last = saved.versions.first() if saved else None
        return render(self.request, self.template_name, {
            "clients": clients,
            "client": client,
            "sections": sections,
            "revision": revision,
            "last_sent": last,
            "has_unsent_changes": bool(last and saved.answers != last.answers),
            "max_length": service.ANSWER_MAX_LENGTH,
        })
