"""A client with at least one record in every table that a copy carries.

`test_registry.py` fails when a copied table has no record here, so a new table also gets a real round trip.
"""

import datetime as dt
from decimal import Decimal

from apps.accounts.models import Membership, Organization, User
from apps.accounts.roles import Role
from apps.boosts.models import Boost
from apps.clients.models import (
    BrandAsset,
    BrandXray,
    Campaign,
    CampaignMessage,
    Client,
    ClientAccess,
    ClientBriefing,
    ClientNetworkHandle,
    XrayActionItem,
)
from apps.core.models import AuditEvent
from apps.core.testing import make_membership, make_organization, make_owner
from apps.crm.models import Lead, LeadMove, OutreachDraft, Proposal, ProposalDocument
from apps.finance.models import AgencyInvoice, ClientScope, FinanceCategory, FinanceEntry, RecurringSeries, TimeEntry
from apps.onboarding.models import Briefing, BriefingVersion, Checklist, ChecklistStep
from apps.portal.models import ApprovalLink, ApprovalLinkAccess, ClientChatMessage
from apps.production.models import (
    Approval,
    ApprovalView,
    BoardColumn,
    Comment,
    ContentItem,
    ContentNetwork,
    ContentVersion,
)
from apps.reports.models import MetricEntry
from apps.strategy.models import (
    Competitor,
    IdentityVersion,
    MonthPlan,
    ResearchClaim,
    SeasonalPick,
    SeasonalProfile,
    StrategyVersion,
)
from apps.tasks.models import Task
from apps.transfer.registry import COPIED

TODAY = dt.date(2026, 12, 29)
NOW = dt.datetime(2026, 12, 29, 15, 4, 5, 123456, tzinfo=dt.UTC)
LINK_TOKEN = "segredo-do-link-de-aprovacao"


class Sample:
    def __init__(self):
        self.agency = make_organization("Agência Origem")
        self.owner = make_owner(self.agency)
        self.creative = make_membership(self.agency, Role.CREATIVE, username="criativa")
        self.contact = make_membership(self.agency, Role.CLIENT, username="contato")
        mine = {"organization": self.agency}
        person = self.creative.user

        self.client = Client.objects.create(name="Padaria", monthly_fee=Decimal("1500.55"), starts_on=TODAY, **mine)
        its = {**mine, "client": self.client}
        self.handle = ClientNetworkHandle.objects.create(network="instagram", handle="padaria", enabled=True, **its)
        ClientAccess.objects.create(membership=self.contact, **its)
        ClientAccess.objects.create(membership=self.creative, **its)
        ClientBriefing.objects.create(objective="Vender pão às 7h", **its)
        xray = BrandXray.objects.create(diagnosis="Forte no bairro", **its)
        action = XrayActionItem.objects.create(xray=xray, text="Refazer a bio", **mine)
        BrandAsset.objects.create(title="Logo", url="https://example.com/logo.png", **its)
        campaign = Campaign.objects.create(name="Natal", starts_on=TODAY, ends_on=TODAY, **its)
        CampaignMessage.objects.create(campaign=campaign, author=person, body="Vamos?", **mine)
        link = ApprovalLink.objects.create(token_hash="a" * 64, token=LINK_TOKEN, created_by=self.owner.user, **its)
        ApprovalLinkAccess.objects.create(approval_link=link, typed_name="Dona Rosa", **mine)
        ClientChatMessage.objects.create(approval_link=link, typed_name="Dona Rosa", body="Oi", **its)

        self.column = BoardColumn.objects.create(name="Fotos", kind="work", position=3, **mine)
        self.post = ContentItem.objects.create(
            title="Pão de queijo", campaign=campaign, column=self.column, planned_for=NOW,
            network_accounts={"instagram": [str(self.handle.pk)]}, **its,
        )
        self.post.assignees.set([person])
        self.deleted_post = ContentItem.objects.create(
            title="Apagado", planned_for=NOW, deleted_at=NOW, deleted_by=person, **its)
        of_post = {**mine, "content": self.post}
        ContentNetwork.objects.create(network="instagram", **of_post)
        version = ContentVersion.objects.create(number=1, caption="Quentinho 🥖", created_by=person, **of_post)
        Approval.objects.create(
            version=version, stage="client", decision="approved", actor=self.contact.user,
            recorded_by=self.owner.user, approval_link=link, **of_post)
        ApprovalView.objects.create(version=version, viewer=self.contact.user, **of_post)
        Comment.objects.create(author=person, body="Troca a foto", **of_post)

        checklist = Checklist.objects.create(kind="onboarding", started_by=person, **its)
        ChecklistStep.objects.create(checklist=checklist, title="Contrato", done_by=person, done_at=NOW, **mine)
        briefing = Briefing.objects.create(answers={"products": "Pão"}, revision=2, **its)
        BriefingVersion.objects.create(
            briefing=briefing, number=1, answers={"products": "Pão"}, sent_by=self.contact.user, **mine)
        SeasonalProfile.objects.create(segments=["food"], **its)
        SeasonalPick.objects.create(
            key="coffee_day", name="Dia do Café", day=TODAY, source="CNA", picked_by=person, **its)
        rival = Competitor.objects.create(name="Pão & Cia", created_by=person, **its)
        ResearchClaim.objects.create(
            kind="fact", topic="competitors", competitor=rival, text="Posta todo dia", source="Instagram",
            observed_on=TODAY, created_by=person, **its)
        strategy = StrategyVersion.objects.create(
            number=1, state="approved", content={"goals": "Vender"}, created_by=person, sent_by=self.owner.user,
            answered_by=self.contact.user, answered_at=NOW, **its)
        IdentityVersion.objects.create(number=1, content={"keep": "O logo"}, created_by=person, **its)
        MonthPlan.objects.create(
            strategy=strategy, starts_on=TODAY, post_time=NOW.time(), posts_per_week=3, assignee=person,
            network_formats={"instagram": ["reels"]}, rows=[{"day": "2026-12-30", "title": "A", "keep": True}],
            created_by=person, **its)
        self.category = FinanceCategory.objects.create(type="income", name="Consultoria", **mine)
        series = RecurringSeries.objects.create(kind="client_fee", frequency="monthly", starts_on=TODAY, **its)
        invoice = AgencyInvoice.objects.create(number="NF 1", issued_on=TODAY, amount=Decimal("1500.55"), **its)
        TimeEntry.objects.create(membership=self.creative, day=TODAY, minutes=90, note="Fotos", **its)
        ClientScope.objects.create(minimum_margin=30, **its)
        FinanceEntry.objects.create(
            invoice=invoice, description="Mensalidade", type="income", category=self.category,
            amount=Decimal("1500.55"), due_date=TODAY, series=series, **its)
        boost = Boost.objects.create(date=TODAY, theme="Natal", budget=Decimal("50.10"), **its)
        MetricEntry.objects.create(
            platform="instagram", metric="followers", month=TODAY.replace(day=1), value=1200, created_by=person, **its)
        self.lead = Lead.objects.create(name="Padaria", owner=self.creative, **mine)  # only its task leads here
        LeadMove.objects.create(lead=self.lead, from_stage="", to_stage="new", moved_by=person, **mine)
        OutreachDraft.objects.create(
            lead=self.lead, text="Olá", evidence="Bio sem link", evidence_date=TODAY, provider="simulated",
            created_by=person, approved_by=person, approved_at=NOW, **mine)
        proposal = Proposal.objects.create(lead=self.lead, title="Plano", amount=Decimal("99.90"), **its)
        ProposalDocument.objects.create(
            proposal=proposal, kind="contract", number=1, sections={"text": "Contrato"}, created_by=self.owner.user,
            sent_on=TODAY, accepted=True, answered_on=TODAY, answered_by="Dona Rosa", **mine)
        self.task = Task.objects.create(
            title="Fotografar", content=self.post, boost=boost, xray_item=action, lead=self.lead, owner=person,
            created_by=self.owner.user, canceled_at=NOW,
            cancel_details={"post_title": "Apagado", "deleted_by_user_id": str(person.pk)}, **its)
        AuditEvent.objects.create(
            actor=person, action="content.created", entity_type="ContentItem", entity_id=self.post.pk,
            metadata={"by_user_id": str(person.pk)}, **mine)

        other = Client.objects.create(name="Outro cliente", **mine)
        self.other_task = Task.objects.create(title="Segredo do outro", client=other, content=self.post, **mine)
        self.other = other


def wipe():
    """An empty instance. Straight to the database: some of these tables refuse a normal delete."""
    ContentItem.assignees.through.objects.all().delete()
    for model in (*(copied.model for copied in reversed(COPIED)), FinanceCategory, BoardColumn, Membership, User,
                  Organization):
        rows = model._base_manager.all()
        rows._raw_delete(rows.db)


def make_target():
    """The other instance: another organization, where the creative already has an account under another id."""
    agency = make_organization("Agência Destino")
    owner = make_membership(agency, Role.OWNER, username="dona-destino")
    creative = make_membership(agency, Role.FREELANCER, username="criativa")
    return agency, owner, creative


__all__ = ["LINK_TOKEN", "NOW", "Sample", "make_target", "wipe"]
