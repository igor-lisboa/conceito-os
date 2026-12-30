"""The company every use case runs in: one of each kind of user, and one of each thing they work with.

"Padaria" is the client these people work on. "Clínica" belongs to the same company, but only the owner sees it.
The posts are assigned to everyone on the team, so a freelancer is tried on work that is theirs. `not_mine` is the
post of the same client that is assigned to the creative only.
"""

import datetime as dt
import time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client as Browser
from django.urls import reverse
from django.utils import timezone

from apps.accounts import mfa
from apps.accounts.models import MFADevice
from apps.accounts.roles import Role
from apps.accounts.team import remove_member
from apps.accounts.tests.test_mfa import rfc6238_code
from apps.boosts.services import create_boost
from apps.clients.campaigns import delete_campaign
from apps.clients.models import Campaign, CampaignMessage, Client, ClientAccess, XrayActionItem
from apps.clients.services import add_xray_action
from apps.core.actors import actor_for
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import DocumentTemplate, Lead, OutreachDraft, Proposal, ProposalDocument
from apps.emails.models import Email
from apps.emails.services import send_email
from apps.finance.entries import create_entry
from apps.finance.models import AgencyInvoice, FinanceCategory, FinanceEntry, TimeEntry
from apps.finance.recurring import create_recurring
from apps.finance.services import ensure_default_categories
from apps.notifications.models import KIND_MESSAGES, Notification
from apps.onboarding.models import ChecklistKind
from apps.onboarding.services import add_step, start_checklist
from apps.portal.general_chat import add_general_message
from apps.portal.links import create_link
from apps.production.comments import add_chat_message, add_comment
from apps.production.composition import build_content_service
from apps.production.domain.content import ContentFormat, VersionData
from apps.production.domain.states import ContentState
from apps.production.models import BoardColumn, ContentItem
from apps.strategy.models import MonthPlan, SeasonalPick, StrategyVersion
from apps.tasks.models import Task

OWNER, MANAGER, CRM_MANAGER = "Owner", "Manager", "Manager + CRM"
CREATIVE, FREELANCER, CLIENT = "Creative", "Freelancer", "Client"
LINK_VISITOR, VISITOR, PLATFORM_ADMIN = "Link visitor", "Visitor", "Platform admin"
KINDS_OF_USER = [OWNER, MANAGER, CRM_MANAGER, CREATIVE, FREELANCER, CLIENT, LINK_VISITOR, VISITOR, PLATFORM_ADMIN]

TEAM_ROLES = {MANAGER: Role.ACCOUNT_MANAGER, CRM_MANAGER: Role.ACCOUNT_MANAGER, CREATIVE: Role.CREATIVE,
              FREELANCER: Role.FREELANCER}
PASSWORD = "senha-de-teste-123"  # the one make_membership sets


class World:
    """Everything the cases need. `kind` is the kind of user now in front of the screen."""

    def __init__(self):
        self.now = timezone.now()
        self.agency = make_organization("Agência Casos")
        self.owner = make_owner(self.agency)
        self.bakery = Client.objects.create(organization=self.agency, name="Padaria", approval_without_login=True)
        self.clinic = Client.objects.create(organization=self.agency, name="Clínica")
        self.people = {OWNER: self.owner}
        for number, (kind, role) in enumerate(TEAM_ROLES.items()):
            self.people[kind] = self._member(role, f"pessoa-{number}", crm_access=kind == CRM_MANAGER)
        self.people[CLIENT] = self._member(Role.CLIENT, "cliente")
        self.admin = get_user_model().objects.create_superuser("plataforma", email="p@example.com", password=PASSWORD)
        # People something is done to.
        self.colleague = self._member(Role.CREATIVE, "colega")
        self.removed = self._member(Role.CREATIVE, "ex-colega")
        remove_member(self.owner, self.removed)
        self.link = create_link(self.owner, self.bakery)
        self.service, self.boss = build_content_service(), actor_for(self.owner)
        self._posts()
        self._work()
        send_email(kind="mention", to=self.owner.user.email, subject="Oi", text="Oi", language="pt-br",
                   organization=self.agency)
        self.email = Email.objects.filter(kind="mention", subject="Oi").first()

    def _member(self, role, username, crm_access=False):
        member = make_membership(self.agency, role, username=username)
        if crm_access:
            member.crm_access = True
            member.save(update_fields=["crm_access"])
        ClientAccess.objects.create(organization=self.agency, client=self.bakery, membership=member)
        return member

    # --- posts ---------------------------------------------------------------------------------------------------

    def _posts(self):
        team = [self.people[kind].user_id for kind in (OWNER, *TEAM_ROLES)]
        self.team_ids = team
        self.draft = self.post("Rascunho", team)
        self.not_mine = self.post("De outra pessoa", [self.people[CREATIVE].user_id])
        self.in_production = self.post("Em produção", team, "production")
        self.internal = self.post("Revisão interna", team, "internal")
        self.waiting = self.post("Aguardando cliente", team, "waiting")
        self.approved = self.post("Aprovado", team, "approved")
        self.scheduled = self.post("Programado", team, "scheduled")
        self.published = self.post("Publicado", team, "published")
        self.deleted_post = self.post("Apagado", team)
        self.service.delete(self.boss, self.deleted_post.pk)

    def post(self, title, assignees, stage="draft"):
        service, boss = self.service, self.boss
        pk = service.create(
            boss, client_id=self.bakery.pk, networks=["instagram"], assignee_ids=assignees,
            planned_for=self.now + dt.timedelta(days=10), title=title, content_format=ContentFormat.FEED.value,
            version=VersionData(caption="Legenda"),
        )
        steps = {
            "production": lambda: [service.move_to(boss, pk, s) for s in (
                ContentState.PLANNED, ContentState.IN_PRODUCTION)],
            "internal": lambda: service.move_to(boss, pk, ContentState.INTERNAL_REVIEW),
            "waiting": lambda: service.decide_internal(boss, pk, approve=True, comment=""),
            "approved": lambda: service.decide_client(actor_for(self.people[CLIENT]), pk, approve=True),
            "scheduled": lambda: service.schedule(boss, pk, when=self.now + dt.timedelta(days=5)),
            "published": lambda: service.mark_published(boss, pk, url="https://example.com/p"),
        }
        if stage != "draft":
            for name, step in steps.items():
                step()
                if name == stage:
                    break
        return ContentItem.objects.get(pk=pk)

    def state(self, post):
        return ContentItem.objects.values_list("state", flat=True).get(pk=post.pk)

    def column(self, kind, position=0):
        return BoardColumn.objects.filter(organization=self.agency, kind=kind, archived_at__isnull=True)[position]

    # --- the rest of the work ------------------------------------------------------------------------------------

    def _work(self):
        agency, bakery, owner = self.agency, self.bakery, self.owner
        self.campaign = Campaign.objects.create(organization=agency, client=bakery, name="Verão")
        self.deleted_campaign = Campaign.objects.create(organization=agency, client=bakery, name="Antiga")
        delete_campaign(owner, self.deleted_campaign)
        add_xray_action(owner, bakery, "Trocar a capa")
        self.xray_item = XrayActionItem.objects.get()
        self.checklist = start_checklist(owner, bakery, ChecklistKind.ONBOARDING.value)
        self.step = self.checklist.steps.first()
        self.own_step = add_step(owner, self.checklist.pk, "operational", "Passo da equipe")
        self.task = Task.objects.create(organization=agency, client=bakery, title="Tarefa", created_by=owner.user)
        self.deleted_task = Task.objects.create(organization=agency, client=bakery, title="Tarefa apagada")
        self.deleted_task.soft_delete(by_user_id=owner.user_id, when=self.now)
        self.lead = Lead.objects.create(organization=agency, name="Lead", contact="lead@example.com")
        self.signed_lead = Lead.objects.create(organization=agency, name="Lead assinado", stage="closed")
        self.proposal = Proposal.objects.create(organization=agency, title="Proposta", amount=100, lead=self.lead)
        self.template = DocumentTemplate.objects.create(
            organization=agency, kind="proposal", name="Modelo", sections={"goals": "Vender mais"})
        self.contract_template = DocumentTemplate.objects.create(
            organization=agency, kind="contract", name="Contrato padrão", sections={"text": "Cláusula 1"},
            reviewed_by="Dra. Ana", reviewed_on=(self.now - dt.timedelta(days=2)).date())
        self.draft_document, self.contract = (
            ProposalDocument.objects.create(
                organization=agency, proposal=self.proposal, kind=kind, number=1, sections=sections)
            for kind, sections in (("proposal", {"goals": "Vender"}), ("contract", {"text": "Cláusula 1"})))
        self.sent_document = ProposalDocument.objects.create(
            organization=agency, kind="proposal", number=1, sections={"goals": "Vender"},
            sent_on=(self.now - dt.timedelta(days=2)).date(),
            in_portal=True, proposal=Proposal.objects.create(
                organization=agency, title="Enviada", amount=100, client=self.bakery))
        ensure_default_categories(owner)
        self.category = FinanceCategory.objects.filter(organization=agency, type="expense").first()
        create_entry(
            owner, description="Internet", entry_type="expense", category_pk=self.category.pk, amount=Decimal("100"),
            due_date=self.now.date(),
        )
        self.entry = FinanceEntry.objects.get()
        self.income = FinanceEntry.objects.create(
            organization=agency, client=self.bakery, description="Fotos", type="income", amount=300,
            due_date=self.now.date(), category=FinanceCategory.objects.filter(organization=agency, type="income")[0])
        self.invoice = AgencyInvoice.objects.create(
            organization=agency, client=self.bakery, number="NF 1", issued_on=self.now.date(), amount=100)
        self.boost = create_boost(owner, client_pk=bakery.pk, date=self.now.date(), metric="followers",
                                  status="active")

    def repeating_entry(self):
        create_recurring(
            self.owner, due_date=self.now.date(), frequency="monthly", day_of_month=self.now.day,
            description="Aluguel", entry_type="expense", category_pk=self.category.pk, amount=Decimal("900"),
        )
        return FinanceEntry.objects.filter(series__isnull=False).order_by("due_date").first()

    # --- things that belong to the person in front of the screen ---------------------------------------------------

    @property
    def me(self):
        """Their account. A visitor has none: the owner's stands in, so the form they send is a real one."""
        return self.admin if self.kind == PLATFORM_ADMIN else self.people.get(self.kind, self.owner).user

    def my_task(self):
        """The task given to this person. Kinds of user who never have one get the shared task."""
        if self.kind in (OWNER, *TEAM_ROLES):
            Task.objects.filter(pk=self.task.pk).update(owner=self.me)
        return self.task

    def agency_task(self):
        """A task without a client, given to another person than the one in front of the screen."""
        other = self.people[MANAGER] if self.kind == OWNER else self.owner
        return Task.objects.create(
            organization=self.agency, title="Renovar o domínio", due_date=self.now.date(), owner=other.user
        )

    def my_time(self):
        """45 minutes of the person in front of the screen. The owner's, for somebody outside the team."""
        return TimeEntry.objects.create(
            organization=self.agency, client=self.bakery, day=self.now.date(), minutes=45,
            membership=self.people.get(self.kind, self.owner))

    def outreach(self, text):
        """The lead with what a draft needs, and a draft with this text when there is one."""
        Lead.objects.filter(pk=self.lead.pk).update(rationale="Bio sem link", lookup_date=self.now.date())
        if text:
            OutreachDraft.objects.create(organization=self.agency, lead=self.lead, text=text, evidence="Bio sem link",
                                         evidence_date=self.now.date(), provider="simulated")

    def strategy(self, state):
        """The only strategy of the bakery, in this state. Complete, so it can be sent."""
        return StrategyVersion.objects.create(
            organization=self.agency, client=self.bakery, number=1, state=state, sent_at=self.now,
            content={"goals": "Vender", "value_proposition": "Pão bom", "instagram": "Reels",
                     "pillars": [{"name": "Receitas", "description": ""}]})

    def seasonal_pick(self):
        return SeasonalPick.objects.create(
            organization=self.agency, client=self.bakery, key="caso", name="Festa", source="Caso",
            day=self.now.date() + dt.timedelta(days=60))

    def month_plan(self):
        day = self.now.date() + dt.timedelta(days=3)
        return MonthPlan.objects.create(
            organization=self.agency, client=self.bakery, strategy=self.strategy("approved"), starts_on=day,
            post_time=dt.time(10), posts_per_week=1, network_formats={"instagram": ["reels"]}, assignee=self.owner.user,
            rows=[{"day": day.isoformat(), "title": "Do plano", "pillar": "Receitas", "seasonal": "", "keep": True}])

    def pending_mfa(self):
        """Two-step sign-in started and not confirmed; gives the code the person's app would show now."""
        device = MFADevice.objects.create(user=self.me, secret=mfa.new_secret(), confirmed=False)
        return rfc6238_code(device.secret, time.time())

    def message(self, where):
        """A message of this person when they can write there; somebody else's when they cannot."""
        author = self.people[self.kind].user if self.kind in self.people else self.owner.user
        if self.kind == PLATFORM_ADMIN:
            author = self.admin
        if where == "note":
            return add_comment(self.draft, author, "Nota")
        if where == "post":
            return add_chat_message(self.waiting, "Oi", author=author)
        if where == "general":
            return add_general_message(self.bakery, "Oi", author=author)
        return CampaignMessage.objects.create(
            organization=self.agency, campaign=self.campaign, author=author, body="Oi")

    def notification(self):
        return Notification.objects.create(
            organization=self.agency, recipient=self.me,
            kind=next(iter(KIND_MESSAGES)), event_key="caso", url=reverse("notification_list"),
        )

    @property
    def token(self):
        """The secret of the approval link. Only the link visitor has the real one."""
        return self.link.token if self.kind == LINK_VISITOR else "um-codigo-errado"

    def browser(self, kind):
        """A signed-in browser for this kind of user."""
        self.kind = kind
        browser = Browser()
        if kind in self.people:
            browser.force_login(self.people[kind].user)
        elif kind == PLATFORM_ADMIN:
            browser.force_login(self.admin)
            browser.post(reverse("organization_open", args=[self.agency.pk]))
        elif kind == LINK_VISITOR:
            browser.get(reverse("approval_link_page", args=[self.link.token]))
        return browser
