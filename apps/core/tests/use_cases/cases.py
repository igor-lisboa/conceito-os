"""How each use case of specs/product/03-use-cases-by-role.md is done: the real route, what is sent, and the proof.

The document says who may do it; this file never does. A case is one of:
  page(id, route, ...)           the person opens a page. Done = the page answers 200.
  download(id, route, ...)       the person asks for a file. Done = a file comes back.
  action(id, route, ..., done=)  the person sends a form. `done` looks at the database and says if it happened.
`w` is the World. `it` is what `first` prepared, for the cases that need something of the person's own.
"""

import datetime as dt
from collections.abc import Callable
from dataclasses import dataclass

from django.urls import reverse

from apps.accounts.models import Membership, MFADevice, Organization
from apps.accounts.roles import Role
from apps.boosts.models import Boost
from apps.clients.models import (
    BrandAsset,
    BrandXray,
    Campaign,
    CampaignMessage,
    Client,
    ClientNetworkHandle,
    XrayActionItem,
)
from apps.crm.models import DocumentTemplate, Lead, Proposal, ProposalDocument
from apps.finance.models import (
    AgencyInvoice,
    ClientScope,
    FinanceCategory,
    FinanceEntry,
    MonthOpeningBalance,
    PersonRate,
    TimeEntry,
)
from apps.notifications.models import Notification, NotificationPreference
from apps.onboarding.models import BriefingVersion, Checklist, ChecklistStep, StandardStep
from apps.portal.models import ApprovalLink, ClientChatMessage
from apps.production.domain.states import ContentState
from apps.production.models import ApprovalView, BoardColumn, Comment, ContentItem
from apps.reports.models import MetricEntry
from apps.strategy.models import (
    AgencyDate,
    Competitor,
    IdentityVersion,
    MonthPlan,
    ResearchClaim,
    SeasonalLeadTime,
    SeasonalPick,
    SeasonalProfile,
    StrategyVersion,
)
from apps.tasks.models import Task

from .world import LINK_VISITOR


@dataclass
class Case:
    id: str
    route: str
    args: Callable = lambda w: []
    query: Callable = lambda w: {}
    data: Callable = lambda w: {}
    done: Callable | None = None  # None = a page
    first: Callable = lambda w, browser: None
    is_file: bool = False


CASES = {}


def _add(case):
    assert case.id not in CASES, case.id
    CASES[case.id] = case


def page(id, route, args=lambda w: [], query=lambda w: {}):
    _add(Case(id, route, args=args, query=query))


def action(id, route, args=lambda w: [], data=lambda w: {}, *, done, first=lambda w, browser: None):
    _add(Case(id, route, args=args, data=data, done=done, first=first))


def download(id, route, args=lambda w: []):
    _add(Case(id, route, args=args, is_file=True))


def moment(w, days):
    return (w.now + dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")


def day(w, days=0):
    return (w.now + dt.timedelta(days=days)).date().isoformat()


def reloaded(thing):
    return type(thing)._base_manager.get(pk=thing.pk)


# --- signing in and one's own account --------------------------------------------------------------------------------

page("UCR-001", "landing")
page("UCR-002", "login")
page("UCR-003", "account")
action("UCR-004", "account", data=lambda w: {"section": "profile", "first_name": "Nome novo", "email": w.me.email},
       done=lambda w: type(w.me).objects.filter(first_name="Nome novo").exists())
action("UCR-005", "account", data=lambda w: {"section": "membership", "phone_country": "BR", "notes": "Nota minha"},
       done=lambda w: Membership.objects.filter(notes="Nota minha").exists())
download("UCR-006", "account_data_export")
action("UCR-007", "mfa_setup", first=lambda w, b: w.pending_mfa(), data=lambda w: {"code": w.it},
       done=lambda w: MFADevice.objects.filter(user=w.me, confirmed=True).exists())
page("UCR-008", "notification_list")
action("UCR-009", "notification_read_all", first=lambda w, b: w.notification(),
       done=lambda w: Notification.objects.filter(event_key="caso", read_at__isnull=False).exists())
action("UCR-010", "notification_settings", data=lambda w: {"inbox_mention": "on"},
       done=lambda w: NotificationPreference.objects.exists())
page("UCR-011", "password_reset")
page("UCR-012", "contact")

# --- the company and its team ----------------------------------------------------------------------------------------

page("UCR-020", "home")
page("UCR-021", "team_list")
action("UCR-022", "team_invite", data=lambda w: {"email": "nova@example.com", "role": "creative",
                                                "clients": [w.bakery.pk]},
       done=lambda w: Membership.objects.filter(user__email="nova@example.com").exists())
action("UCR-023", "team_edit", args=lambda w: [w.colleague.pk], data=lambda w: {"role": "freelancer",
                                                                               "clients": [w.bakery.pk]},
       done=lambda w: reloaded(w.colleague).role == Role.FREELANCER.value)
action("UCR-024", "team_profile", args=lambda w: [w.colleague.pk], data=lambda w: {"notes": "Pontual",
                                                                                  "phone_country": "BR"},
       done=lambda w: reloaded(w.colleague).notes == "Pontual")
action("UCR-025", "team_remove", args=lambda w: [w.colleague.pk],
       done=lambda w: reloaded(w.colleague).deleted_at is not None)
action("UCR-026", "team_restore", args=lambda w: [w.removed.pk],
       done=lambda w: reloaded(w.removed).deleted_at is None)
action("UCR-027", "team_anonymize", args=lambda w: [w.removed.pk],
       done=lambda w: not type(w.removed.user).objects.filter(username="ex-colega").exists())
download("UCR-028", "team_data_export", args=lambda w: [w.colleague.pk])
action("UCR-029", "team_crm_access", args=lambda w: [w.people["Manager"].pk], data=lambda w: {"allowed": "1"},
       done=lambda w: reloaded(w.people["Manager"]).crm_access)
action("UCR-030", "organization_settings",
       data=lambda w: {"name": "Agência Nova", "timezone": "America/Sao_Paulo", "task_reminder_days": 3,
                       "currencies": ["BRL"]},
       done=lambda w: reloaded(w.agency).name == "Agência Nova")
page("UCR-031", "audit_log")
page("UCR-032", "organization_list")
page("UCR-034", "design_guide")
page("UCR-285", "email_list")
page("UCR-286", "email_detail", args=lambda w: [w.email.pk])
action("UCR-287", "email_resend", args=lambda w: [w.email.pk], done=lambda w: w.email.attempts.count() == 2)
action("UCR-033", "organization_create",
       data=lambda w: {"name": "Outra empresa", "timezone": "America/Sao_Paulo", "owner_name": "Lia",
                       "owner_email": "lia@example.com"},
       done=lambda w: Organization.objects.filter(name="Outra empresa").exists())

# --- clients ---------------------------------------------------------------------------------------------------------

page("UCR-040", "client_list")
page("UCR-041", "client_detail", args=lambda w: [w.bakery.pk])
page("UCR-042", "client_detail", args=lambda w: [w.clinic.pk])
action("UCR-043", "client_create", data=lambda w: {"name": "Floricultura", "approval_mode": "any_one"},
       done=lambda w: Client.objects.filter(name="Floricultura").exists())
action("UCR-044", "client_edit", args=lambda w: [w.bakery.pk],
       data=lambda w: {"name": "Padaria Nova", "approval_mode": "any_one"},
       done=lambda w: reloaded(w.bakery).name == "Padaria Nova")
action("UCR-045", "client_edit_networks", args=lambda w: [w.bakery.pk],
       data=lambda w: {"instagram_id": ["", ""], "instagram_handle": ["padaria", "padaria.rio"]},
       done=lambda w: ClientNetworkHandle.objects.filter(client=w.bakery, network="instagram").count() == 2)
action("UCR-046", "client_edit_admin", args=lambda w: [w.bakery.pk], data=lambda w: {"plan": "Ouro", "active": "on"},
       done=lambda w: reloaded(w.bakery).plan == "Ouro")
action("UCR-047", "client_approval_link", args=lambda w: [w.bakery.pk], data=lambda w: {"action": "revoke"},
       done=lambda w: ApprovalLink.objects.filter(revoked_at__isnull=False).exists())
page("UCR-048", "brand_xray", query=lambda w: {"client": w.bakery.pk})
action("UCR-049", "brand_xray", data=lambda w: {"client": w.bakery.pk, "persona": "Famílias do bairro"},
       done=lambda w: BrandXray.objects.filter(persona="Famílias do bairro").exists())
action("UCR-050", "xray_item_add", data=lambda w: {"client": w.bakery.pk, "text": "Novo destaque"},
       done=lambda w: XrayActionItem.objects.filter(text="Novo destaque").exists())
action("UCR-051", "xray_item_cycle", args=lambda w: [w.xray_item.pk],
       done=lambda w: reloaded(w.xray_item).status != w.xray_item.status)
action("UCR-052", "xray_item_delete", args=lambda w: [w.xray_item.pk],
       done=lambda w: not XrayActionItem.objects.filter(pk=w.xray_item.pk).exists())
action("UCR-053", "client_asset_create", args=lambda w: [w.bakery.pk],
       data=lambda w: {"title": "Logo", "kind": "logo", "url": "https://example.com/logo"},
       done=lambda w: BrandAsset.objects.exists())
page("UCR-054", "client_campaigns", args=lambda w: [w.bakery.pk])
page("UCR-055", "campaign_detail", args=lambda w: [w.bakery.pk, w.campaign.pk])
action("UCR-056", "client_campaigns", args=lambda w: [w.bakery.pk], data=lambda w: {"name": "Páscoa"},
       done=lambda w: Campaign.objects.filter(name="Páscoa").exists())
action("UCR-057", "campaign_edit", args=lambda w: [w.bakery.pk, w.campaign.pk], data=lambda w: {"name": "Verão 2"},
       done=lambda w: reloaded(w.campaign).name == "Verão 2")
action("UCR-058", "campaign_delete", args=lambda w: [w.bakery.pk, w.campaign.pk],
       done=lambda w: Campaign.all_objects.get(pk=w.campaign.pk).deleted_at is not None)
action("UCR-059", "campaign_restore", args=lambda w: [w.bakery.pk, w.deleted_campaign.pk],
       done=lambda w: Campaign.objects.filter(pk=w.deleted_campaign.pk).exists())
action("UCR-060", "campaign_chat", args=lambda w: [w.bakery.pk, w.campaign.pk], data=lambda w: {"body": "Vamos lá"},
       done=lambda w: CampaignMessage.objects.filter(body="Vamos lá").exists())
page("UCR-061", "campaign_chat_thread", args=lambda w: [w.bakery.pk, w.campaign.pk])
action("UCR-062", "campaign_chat_edit", args=lambda w: [w.bakery.pk, w.campaign.pk, w.it.pk],
       data=lambda w: {"body": "Corrigido"}, first=lambda w, b: w.message("campaign"),
       done=lambda w: CampaignMessage.objects.filter(body="Corrigido").exists())
action("UCR-063", "campaign_chat_delete", args=lambda w: [w.bakery.pk, w.campaign.pk, w.it.pk],
       first=lambda w, b: w.message("campaign"),
       done=lambda w: not CampaignMessage.objects.filter(campaign=w.campaign).exists() and w.it is not None)
page("UCR-064", "client_chat", args=lambda w: [w.bakery.pk])
action("UCR-065", "client_chat", args=lambda w: [w.bakery.pk], data=lambda w: {"body": "Bom dia"},
       done=lambda w: ClientChatMessage.objects.filter(body="Bom dia").exists())
page("UCR-066", "client_chat_thread", args=lambda w: [w.bakery.pk])
action("UCR-067", "client_chat_edit", args=lambda w: [w.bakery.pk, w.it.pk], data=lambda w: {"body": "Corrigido"},
       first=lambda w, b: w.message("general"),
       done=lambda w: ClientChatMessage.objects.filter(body="Corrigido").exists())
action("UCR-068", "client_chat_delete", args=lambda w: [w.bakery.pk, w.it.pk],
       first=lambda w, b: w.message("general"),
       done=lambda w: w.it is not None and not ClientChatMessage.objects.filter(pk=w.it.pk).exists())
action("UCR-069", "client_edit_admin", args=lambda w: [w.bakery.pk], data=lambda w: {"plan": ""},
       done=lambda w: reloaded(w.bakery).archived_at is not None)

# --- posts and the board ---------------------------------------------------------------------------------------------

page("UCR-080", "content_list")
page("UCR-081", "content_board")
page("UCR-082", "content_calendar", query=lambda w: {"client": w.bakery.pk})
page("UCR-083", "content_detail", args=lambda w: [w.draft.pk])
page("UCR-084", "content_detail", args=lambda w: [w.not_mine.pk])
page("UCR-085", "content_edit", args=lambda w: [w.draft.pk])
page("UCR-086", "content_compare", args=lambda w: [w.draft.pk])
page("UCR-087", "content_approval_progress", args=lambda w: [w.waiting.pk])
action("UCR-088", "content_create",
       data=lambda w: {"client": w.bakery.pk, "title": "Post novo", "networks": ["instagram"],
                       "formats": ["instagram:static"], "assignees": [w.owner.user_id], "planned_for": moment(w, 9)},
       done=lambda w: ContentItem.objects.filter(title="Post novo").exists())
action("UCR-089", "content_edit", args=lambda w: [w.draft.pk],
       data=lambda w: {"tab": "information", "title": "Título novo", "networks": ["instagram"],
                       "formats": ["instagram:static"], "assignees": w.team_ids, "caption": "Legenda",
                       "base_version": w.draft.versions.latest("number").number},
       done=lambda w: reloaded(w.draft).title == "Título novo")
action("UCR-090", "content_edit", args=lambda w: [w.draft.pk],
       data=lambda w: {"tab": "media", "media_url": "https://example.com/arte"},
       done=lambda w: w.draft.versions.latest("number").media_url == "https://example.com/arte")
action("UCR-091", "content_version", args=lambda w: [w.draft.pk], data=lambda w: {"caption": "Outra legenda"},
       done=lambda w: w.draft.versions.latest("number").caption == "Outra legenda")
action("UCR-092", "content_reschedule", args=lambda w: [w.draft.pk],
       data=lambda w: {"planned_for": moment(w, 20), "reason": "Feriado"},
       done=lambda w: reloaded(w.draft).planned_for != w.draft.planned_for)
action("UCR-093", "content_move", args=lambda w: [w.draft.pk],
       data=lambda w: {"column": w.column("work", 2).pk},
       done=lambda w: reloaded(w.draft).column_id == w.column("work", 2).pk)
action("UCR-094", "content_move", args=lambda w: [w.internal.pk],
       data=lambda w: {"column": w.column("client_approval").pk},
       done=lambda w: w.state(w.internal) == ContentState.CLIENT_REVIEW.value)
action("UCR-095", "content_move", args=lambda w: [w.waiting.pk],
       data=lambda w: {"column": w.column("adjustment").pk, "reason": "Trocar a foto"},
       done=lambda w: w.state(w.waiting) == ContentState.CHANGES_REQUESTED.value)
action("UCR-096", "content_action", args=lambda w: [w.in_production.pk, "send_internal_review"],
       done=lambda w: w.state(w.in_production) == ContentState.INTERNAL_REVIEW.value)
action("UCR-097", "content_action", args=lambda w: [w.internal.pk, "approve_internal"],
       done=lambda w: w.state(w.internal) == ContentState.CLIENT_REVIEW.value)
action("UCR-098", "content_action", args=lambda w: [w.internal.pk, "reject_internal"],
       data=lambda w: {"comment": "Rever o texto"},
       done=lambda w: w.state(w.internal) != ContentState.INTERNAL_REVIEW.value)
action("UCR-099", "content_manual_approval", args=lambda w: [w.waiting.pk],
       data=lambda w: {"approvers": [w.people["Client"].user_id], "reason": "Aprovou por telefone"},
       done=lambda w: w.state(w.waiting) == ContentState.APPROVED.value)
action("UCR-100", "content_action", args=lambda w: [w.approved.pk, "schedule"],
       data=lambda w: {"scheduled_for": moment(w, 4)},
       done=lambda w: w.state(w.approved) == ContentState.SCHEDULED.value)
action("UCR-101", "content_action", args=lambda w: [w.scheduled.pk, "unschedule"],
       done=lambda w: w.state(w.scheduled) == ContentState.APPROVED.value)
action("UCR-102", "content_action", args=lambda w: [w.scheduled.pk, "mark_published"],
       data=lambda w: {"link": "https://example.com/post"},
       done=lambda w: w.state(w.scheduled) == ContentState.PUBLISHED.value)
action("UCR-103", "content_action", args=lambda w: [w.published.pk, "undo_publish"],
       data=lambda w: {"comment": "Saiu errado"},
       done=lambda w: w.state(w.published) != ContentState.PUBLISHED.value)
action("UCR-104", "content_action", args=lambda w: [w.scheduled.pk, "mark_failed"],
       data=lambda w: {"comment": "A rede recusou"},
       done=lambda w: w.state(w.scheduled) == ContentState.FAILED.value)
action("UCR-105", "content_duplicate", args=lambda w: [w.draft.pk],
       first=lambda w, b: ContentItem.objects.count(), done=lambda w: ContentItem.objects.count() == w.it + 1)
action("UCR-106", "content_delete", args=lambda w: [w.draft.pk],
       done=lambda w: not ContentItem.objects.filter(pk=w.draft.pk).exists())
page("UCR-107", "content_deleted")
action("UCR-108", "content_restore", args=lambda w: [w.deleted_post.pk],
       done=lambda w: ContentItem.objects.filter(pk=w.deleted_post.pk).exists())
action("UCR-109", "content_comment", args=lambda w: [w.draft.pk], data=lambda w: {"body": "Nota interna"},
       done=lambda w: Comment.objects.filter(body="Nota interna").exists())
action("UCR-110", "content_comment_edit", args=lambda w: [w.draft.pk, w.it.pk], data=lambda w: {"body": "Corrigido"},
       first=lambda w, b: w.message("note"), done=lambda w: Comment.objects.filter(body="Corrigido").exists())
action("UCR-111", "content_comment_delete", args=lambda w: [w.draft.pk, w.it.pk],
       first=lambda w, b: w.message("note"),
       done=lambda w: w.it is not None and not Comment.objects.filter(pk=w.it.pk).exists())
action("UCR-112", "content_chat", args=lambda w: [w.waiting.pk], data=lambda w: {"body": "Olá, cliente"},
       done=lambda w: Comment.objects.filter(body="Olá, cliente").exists())
page("UCR-113", "content_chat_thread", args=lambda w: [w.waiting.pk])
page("UCR-114", "team_approvals")
page("UCR-115", "board_settings")
action("UCR-116", "board_column_action", data=lambda w: {"action": "add", "name": "Legendas"},
       done=lambda w: BoardColumn.objects.filter(name="Legendas").exists())
action("UCR-117", "content_version", args=lambda w: [w.not_mine.pk], data=lambda w: {"caption": "Outra legenda"},
       done=lambda w: w.not_mine.versions.latest("number").caption == "Outra legenda")
action("UCR-118", "focus_start", data=lambda w: {"client": w.bakery.pk, "next": "/dashboard/"},
       first=lambda w, b: setattr(w, "browser_now", b),
       done=lambda w: str(w.bakery.pk) in str(dict(w.browser_now.session)))

# --- tasks -----------------------------------------------------------------------------------------------------------

action("UCR-130", "task_create",
       data=lambda w: {"title": "Tarefa nova", "client": w.bakery.pk, "due_date": day(w, 2)},
       done=lambda w: Task.objects.filter(title="Tarefa nova").exists())
action("UCR-131", "task_edit", args=lambda w: [w.it.pk],
       data=lambda w: {"title": "Outro nome", "client": w.bakery.pk, "due_date": day(w, 2)},
       first=lambda w, b: w.my_task(), done=lambda w: Task.objects.filter(title="Outro nome").exists())
action("UCR-132", "task_toggle", args=lambda w: [w.it.pk], first=lambda w, b: w.my_task(),
       done=lambda w: reloaded(w.task).done_at is not None)
action("UCR-133", "task_delete", args=lambda w: [w.it.pk], first=lambda w, b: w.my_task(),
       done=lambda w: Task.all_objects.get(pk=w.task.pk).deleted_at is not None)
action("UCR-134", "task_toggle", args=lambda w: [w.task.pk],
       done=lambda w: reloaded(w.task).done_at is not None)
page("UCR-135", "task_deleted")
action("UCR-136", "task_restore", args=lambda w: [w.deleted_task.pk],
       done=lambda w: Task.objects.filter(pk=w.deleted_task.pk).exists())
action("UCR-137", "task_toggle", args=lambda w: [w.it.pk], first=lambda w, b: w.agency_task(),
       done=lambda w: reloaded(w.it).done_at is not None)

# --- onboarding ------------------------------------------------------------------------------------------------------

page("UCR-140", "onboarding", query=lambda w: {"client": w.bakery.pk})
action("UCR-141", "onboarding_step_tick", args=lambda w: [w.step.pk], data=lambda w: {"done": "1"},
       done=lambda w: reloaded(w.step).done_at is not None)
action("UCR-142", "onboarding_step_note", args=lambda w: [w.step.pk], data=lambda w: {"note": "Falta o CNPJ"},
       done=lambda w: reloaded(w.step).note == "Falta o CNPJ")
action("UCR-143", "onboarding_step_add", args=lambda w: [w.checklist.pk],
       data=lambda w: {"area": "operational", "title": "Pedir senhas do site"},
       done=lambda w: ChecklistStep.objects.filter(title="Pedir senhas do site").exists())
action("UCR-144", "onboarding_step_hide", args=lambda w: [w.step.pk], data=lambda w: {"hidden": "1"},
       done=lambda w: reloaded(w.step).hidden_at is not None)
action("UCR-145", "onboarding_step_delete", args=lambda w: [w.own_step.pk],
       done=lambda w: not ChecklistStep.objects.filter(pk=w.own_step.pk).exists())
action("UCR-146", "onboarding_start", data=lambda w: {"client": w.bakery.pk, "kind": "offboarding"},
       done=lambda w: Checklist.objects.filter(kind="offboarding").exists())

page("UCR-147", "onboarding_standard")
action("UCR-148", "onboarding_standard_change",
       data=lambda w: {"kind": "onboarding", "action": "add", "area": "financial", "title": "Pedir a nota fiscal"},
       done=lambda w: StandardStep.objects.filter(name="Pedir a nota fiscal").exists())

page("UCR-149", "client_answers", args=lambda w: [w.bakery.pk])

# --- leads and proposals ---------------------------------------------------------------------------------------------

page("UCR-150", "lead_board")
page("UCR-151", "lead_detail", args=lambda w: [w.lead.pk])
action("UCR-152", "lead_create",
       data=lambda w: {"name": "Lead novo", "source": "referral", "stage": "to_contact", "fit": "high",
                       "owner": w.owner.pk, "lookup_date": day(w), "rationale": "Bom encaixe"},
       done=lambda w: Lead.objects.filter(name="Lead novo").exists())
action("UCR-153", "lead_edit", args=lambda w: [w.lead.pk],
       data=lambda w: {"name": "Lead editado", "source": "referral", "stage": "to_contact", "fit": "high",
                       "owner": w.owner.pk, "lookup_date": day(w), "rationale": "Bom encaixe"},
       done=lambda w: reloaded(w.lead).name == "Lead editado")
action("UCR-154", "lead_stage", args=lambda w: [w.lead.pk], data=lambda w: {"stage": "hot"},
       done=lambda w: reloaded(w.lead).stage == "hot")
action("UCR-155", "lead_convert", args=lambda w: [w.signed_lead.pk],
       done=lambda w: reloaded(w.signed_lead).client_id is not None)
download("UCR-156", "lead_data_export", args=lambda w: [w.lead.pk])
action("UCR-157", "lead_anonymize", args=lambda w: [w.lead.pk],
       done=lambda w: reloaded(w.lead).anonymized_at is not None)
action("UCR-281", "lead_draft", args=lambda w: [w.lead.pk], first=lambda w, b: w.outreach(None),
       data=lambda w: {"action": "write"}, done=lambda w: w.lead.drafts.exists())
action("UCR-282", "lead_draft", args=lambda w: [w.lead.pk], first=lambda w, b: w.outreach("Oi"),
       data=lambda w: {"action": "save", "text": "Olá"}, done=lambda w: w.lead.drafts.filter(text="Olá").exists())
action("UCR-283", "lead_draft", args=lambda w: [w.lead.pk], first=lambda w, b: w.outreach("Oi"),
       data=lambda w: {"action": "approve", "text": "Oi"},
       done=lambda w: w.lead.drafts.filter(approved_at__isnull=False).exists())
action("UCR-284", "lead_draft", args=lambda w: [w.lead.pk], first=lambda w, b: w.outreach("Oi"),
       data=lambda w: {"action": "discard"}, done=lambda w: not w.lead.drafts.exists())
page("UCR-158", "lead_outcome_month", args=lambda w: ["closed", w.now.strftime("%Y-%m")])
page("UCR-159", "proposal_list")
action("UCR-160", "proposal_create", data=lambda w: {"title": "Plano anual", "amount": "1200", "status": "draft"},
       done=lambda w: Proposal.objects.filter(title="Plano anual").exists())
action("UCR-161", "proposal_status", args=lambda w: [w.proposal.pk], data=lambda w: {"status": "sent"},
       done=lambda w: reloaded(w.proposal).status == "sent")

page("UCR-162", "proposal_detail", args=lambda w: [w.sent_document.proposal_id])
action("UCR-163", "proposal_document_start", args=lambda w: [w.sent_document.proposal_id],
       data=lambda w: {"kind": "proposal", "template": w.template.pk},
       done=lambda w: ProposalDocument.objects.filter(proposal=w.sent_document.proposal, number=2).exists())
action("UCR-164", "proposal_document", args=lambda w: [w.draft_document.pk], data=lambda w: {"goals": "Vender o dobro"},
       done=lambda w: reloaded(w.draft_document).sections == {"goals": "Vender o dobro"})
page("UCR-165", "proposal_document_print", args=lambda w: [w.sent_document.pk])
action("UCR-166", "proposal_document_sent", args=lambda w: [w.draft_document.pk], data=lambda w: {"on": day(w, -1)},
       done=lambda w: reloaded(w.draft_document).sent_on is not None)
action("UCR-167", "proposal_document_answer", args=lambda w: [w.sent_document.pk],
       data=lambda w: {"answer": "accepted", "name": "Dona Rosa", "on": day(w, -1)},
       done=lambda w: reloaded(w.sent_document).accepted is True)
page("UCR-168", "document_template_list")
action("UCR-169", "document_template_create", data=lambda w: {"name": "Outro modelo", "goals": "Crescer"},
       done=lambda w: DocumentTemplate.objects.filter(name="Outro modelo").exists())
action("UCR-183", "document_template", args=lambda w: [w.template.pk],
       data=lambda w: {"name": "Modelo novo", "goals": "Crescer"},
       done=lambda w: reloaded(w.template).name == "Modelo novo")
action("UCR-184", "document_template_delete", args=lambda w: [w.template.pk],
       done=lambda w: reloaded(w.template).deleted_at is not None)
page("UCR-185", "proposal_document", args=lambda w: [w.contract.pk])
action("UCR-186", "document_template_review", args=lambda w: [w.contract_template.pk],
       data=lambda w: {"reviewer": "Dr. Caio", "on": day(w, -1)},
       done=lambda w: reloaded(w.contract_template).reviewed_by == "Dr. Caio")

# --- finance ---------------------------------------------------------------------------------------------------------


def _entry(w, name):
    return {"description": name, "entry_type": "expense", "category": w.category.pk, "amount": "120,00",
            "due_date": day(w), "status": "pending", "currency": "BRL"}


page("UCR-170", "finance_entries")
page("UCR-171", "finance_cash_flow")
page("UCR-172", "finance_annual")
page("UCR-173", "finance_categories")
action("UCR-174", "finance_entry_create", data=lambda w: _entry(w, "Aluguel"),
       done=lambda w: FinanceEntry.objects.filter(description="Aluguel").exists())
action("UCR-175", "finance_entry_edit", args=lambda w: [w.entry.pk], data=lambda w: _entry(w, "Internet nova"),
       done=lambda w: reloaded(w.entry).description == "Internet nova")
action("UCR-176", "finance_entry_status", args=lambda w: [w.entry.pk], data=lambda w: {"status": "paid"},
       done=lambda w: reloaded(w.entry).status == "paid")
action("UCR-177", "finance_entry_delete", args=lambda w: [w.entry.pk],
       done=lambda w: not FinanceEntry.objects.filter(pk=w.entry.pk).exists())
action("UCR-178", "finance_entry_stop", args=lambda w: [w.it.pk], first=lambda w, b: w.repeating_entry(),
       done=lambda w: FinanceEntry.objects.filter(series=w.it.series).count() == 1)
action("UCR-179", "finance_opening_balance",
       data=lambda w: {"month": w.now.strftime("%Y-%m"), "amount": "500,00", "currency": "BRL"},
       done=lambda w: MonthOpeningBalance.objects.exists())
action("UCR-180", "finance_category_create", data=lambda w: {"type": "expense", "name": "Café"},
       done=lambda w: FinanceCategory.objects.filter(name="Café").exists())
action("UCR-181", "finance_category_rename", args=lambda w: [w.category.pk], data=lambda w: {"name": "Outro nome"},
       done=lambda w: reloaded(w.category).name == "Outro nome")
action("UCR-182", "finance_category_archive", args=lambda w: [w.category.pk],
       done=lambda w: reloaded(w.category).is_archived)

# --- boosts and reports ----------------------------------------------------------------------------------------------


def _boost(w, theme):
    return {"client_pk": w.bakery.pk, "date": day(w), "metric": "followers", "status": "active", "theme": theme}


page("UCR-190", "boosts_list")
action("UCR-191", "boosts_create", data=lambda w: _boost(w, "Pão quente"),
       done=lambda w: Boost.objects.filter(theme="Pão quente").exists())
action("UCR-192", "boosts_edit", args=lambda w: [w.boost.pk], data=lambda w: _boost(w, "Pão frio"),
       done=lambda w: reloaded(w.boost).theme == "Pão frio")
action("UCR-193", "boosts_delete", args=lambda w: [w.boost.pk],
       done=lambda w: not Boost.objects.filter(pk=w.boost.pk).exists())
page("UCR-194", "report", query=lambda w: {"client": w.bakery.pk})
action("UCR-195", "metric_entry",
       data=lambda w: {"client": w.bakery.pk, "platform": "instagram", "metric": "reach",
                       "month": w.now.strftime("%Y-%m"), "value": "100"},
       done=lambda w: MetricEntry.objects.exists())

# --- invoices, margin and hours --------------------------------------------------------------------------------------

page("UCR-250", "finance_invoices")
action("UCR-251", "finance_invoice_create",
       data=lambda w: {"client": w.bakery.pk, "number": "NF 77", "issued_on": day(w, -1), "entry": [w.income.pk]},
       done=lambda w: AgencyInvoice.objects.filter(number="NF 77").exists())
action("UCR-252", "finance_invoice_cancel", args=lambda w: [w.invoice.pk],
       done=lambda w: reloaded(w.invoice).canceled_at is not None)
page("UCR-253", "finance_margin")
action("UCR-254", "finance_client_margin", args=lambda w: [w.bakery.pk], data=lambda w: {"minimum_margin": "30"},
       done=lambda w: ClientScope.objects.filter(minimum_margin=30).exists())
action("UCR-255", "finance_rates",
       data=lambda w: {"person": w.colleague.pk, "amount": "50,00", "starts_on": day(w, -1)},
       done=lambda w: PersonRate.objects.exists())
action("UCR-256", "my_hours",
       data=lambda w: {"client": w.bakery.pk, "day": day(w, -1), "hours": "1", "minutes": "30"},
       done=lambda w: TimeEntry.objects.filter(minutes=90).exists())
action("UCR-257", "my_hours_delete", args=lambda w: [w.it.pk], first=lambda w, b: w.my_time(),
       done=lambda w: not TimeEntry.objects.filter(minutes=45).exists())

# --- the client portal -----------------------------------------------------------------------------------------------

page("UCR-200", "portal_list")
page("UCR-201", "portal_detail", args=lambda w: [w.waiting.pk])
action("UCR-202", "portal_review_decision", args=lambda w: [w.waiting.pk], data=lambda w: {"decision": "approve"},
       done=lambda w: w.state(w.waiting) == ContentState.APPROVED.value)
action("UCR-203", "portal_review_decision", args=lambda w: [w.waiting.pk],
       data=lambda w: {"decision": "request_changes", "comment": "Trocar a foto"},
       done=lambda w: w.state(w.waiting) == ContentState.CHANGES_REQUESTED.value)
action("UCR-204", "portal_review_undo", args=lambda w: [w.approved.pk],
       done=lambda w: w.state(w.approved) == ContentState.CLIENT_REVIEW.value)
action("UCR-205", "portal_comment", args=lambda w: [w.waiting.pk], data=lambda w: {"body": "Gostei"},
       done=lambda w: Comment.objects.filter(body="Gostei").exists())
action("UCR-206", "portal_chat_edit", args=lambda w: [w.waiting.pk, w.it.pk], data=lambda w: {"body": "Corrigido"},
       first=lambda w, b: w.message("post"), done=lambda w: Comment.objects.filter(body="Corrigido").exists())
action("UCR-207", "portal_chat_delete", args=lambda w: [w.waiting.pk, w.it.pk], first=lambda w, b: w.message("post"),
       done=lambda w: w.it is not None and not Comment.objects.filter(pk=w.it.pk).exists())
action("UCR-208", "portal_general_comment", args=lambda w: [w.bakery.pk], data=lambda w: {"body": "Bom dia"},
       done=lambda w: ClientChatMessage.objects.filter(body="Bom dia").exists())
action("UCR-209", "portal_general_edit", args=lambda w: [w.bakery.pk, w.it.pk], data=lambda w: {"body": "Corrigido"},
       first=lambda w, b: w.message("general"),
       done=lambda w: ClientChatMessage.objects.filter(body="Corrigido").exists())
action("UCR-210", "portal_general_delete", args=lambda w: [w.bakery.pk, w.it.pk],
       first=lambda w, b: w.message("general"),
       done=lambda w: w.it is not None and not ClientChatMessage.objects.filter(pk=w.it.pk).exists())
page("UCR-211", "portal_chat_thread", args=lambda w: [w.waiting.pk])
page("UCR-212", "portal_general_chat_thread", args=lambda w: [w.bakery.pk])
page("UCR-213", "portal_approval_progress", args=lambda w: [w.waiting.pk])
action("UCR-214", "portal_seen", data=lambda w: {"post": [w.waiting.pk]},
       done=lambda w: ApprovalView.objects.filter(content=w.waiting).exists())
page("UCR-215", "portal_calendar")
page("UCR-216", "portal_results")
page("UCR-217", "portal_files")
page("UCR-218", "portal_contact")
page("UCR-219", "portal_detail", args=lambda w: [w.draft.pk])
page("UCR-220", "portal_briefing")
page("UCR-222", "portal_document", args=lambda w: [w.sent_document.pk])
action("UCR-221", "portal_briefing", data=lambda w: {
    "action": "send", "revision": "0", "goal": "sell", "sells_to": "people", "audience_people": "Vizinhos",
    "products": "Pão"}, done=lambda w: BriefingVersion.objects.exists())

# --- the approval link -----------------------------------------------------------------------------------------------


def _by_link(route, where, pk):
    """A message this visitor sent from this browser. Without the real link, somebody else's message."""
    def send(w, browser):
        if w.kind != LINK_VISITOR:
            return w.message(where)
        browser.post(reverse(route, args=[w.token, pk(w)]), {"body": "Oi", "typed_name": "Maria"})
        return (Comment if where == "post" else ClientChatMessage).objects.latest("created_at")
    return send


POST_MESSAGE = _by_link("approval_link_chat", "post", lambda w: w.waiting.pk)
GENERAL_MESSAGE = _by_link("approval_link_general_chat", "general", lambda w: w.bakery.pk)

page("UCR-230", "approval_link_page", args=lambda w: [w.token])
action("UCR-231", "approval_link_decide", args=lambda w: [w.token, w.waiting.pk],
       data=lambda w: {"decision": "approve", "typed_name": "Maria"},
       done=lambda w: w.state(w.waiting) == ContentState.APPROVED.value)
action("UCR-232", "approval_link_decide", args=lambda w: [w.token, w.waiting.pk],
       data=lambda w: {"decision": "request_changes", "typed_name": "Maria", "comment": "Trocar a foto"},
       done=lambda w: w.state(w.waiting) == ContentState.CHANGES_REQUESTED.value)
action("UCR-233", "approval_link_chat", args=lambda w: [w.token, w.waiting.pk],
       data=lambda w: {"body": "Gostei", "typed_name": "Maria"},
       done=lambda w: Comment.objects.filter(body="Gostei").exists())
action("UCR-234", "approval_link_general_chat", args=lambda w: [w.token, w.bakery.pk],
       data=lambda w: {"body": "Bom dia", "typed_name": "Maria"},
       done=lambda w: ClientChatMessage.objects.filter(body="Bom dia").exists())
page("UCR-235", "approval_link_chat_thread", args=lambda w: [w.token, w.waiting.pk])
page("UCR-236", "approval_link_general_chat_thread", args=lambda w: [w.token, w.bakery.pk])
action("UCR-237", "approval_link_comment_edit", args=lambda w: [w.token, w.it.pk], data=lambda w: {"body": "Corrigido"},
       first=POST_MESSAGE, done=lambda w: Comment.objects.filter(body="Corrigido").exists())
action("UCR-238", "approval_link_comment_delete", args=lambda w: [w.token, w.it.pk], first=POST_MESSAGE,
       done=lambda w: w.it is not None and not Comment.objects.filter(pk=w.it.pk).exists())
action("UCR-239", "approval_link_general_edit", args=lambda w: [w.token, w.it.pk], data=lambda w: {"body": "Corrigido"},
       first=GENERAL_MESSAGE, done=lambda w: ClientChatMessage.objects.filter(body="Corrigido").exists())
action("UCR-240", "approval_link_general_delete", args=lambda w: [w.token, w.it.pk], first=GENERAL_MESSAGE,
       done=lambda w: w.it is not None and not ClientChatMessage.objects.filter(pk=w.it.pk).exists())
action("UCR-241", "approval_link_seen", args=lambda w: [w.token],
       data=lambda w: {"post": [w.waiting.pk], "typed_name": "Maria"},
       done=lambda w: ApprovalView.objects.filter(content=w.waiting).exists())
action("UCR-242", "approval_link_decide", args=lambda w: [w.token, w.draft.pk],
       data=lambda w: {"decision": "approve", "typed_name": "Maria"},
       done=lambda w: w.state(w.draft) == ContentState.APPROVED.value)

# --- strategy, identity and seasonal dates ---------------------------------------------------------------------------


def bakery(w):
    return [w.bakery.pk]


def strategy_is(state):
    return lambda w: StrategyVersion.objects.filter(state=state).exists()


page("UCR-260", "client_dna", args=bakery)
page("UCR-261", "client_research", args=bakery)
action("UCR-262", "client_research", args=bakery,
       data=lambda w: {"action": "claim", "kind": "hypothesis", "topic": "brand", "text": "Cor escura"},
       done=lambda w: ResearchClaim.objects.exists())
action("UCR-263", "client_research", args=bakery, data=lambda w: {"action": "competitor", "name": "Rival"},
       done=lambda w: Competitor.objects.exists())
page("UCR-264", "client_strategy", args=bakery)
action("UCR-265", "client_strategy", args=bakery, data=lambda w: {"action": "start"}, done=strategy_is("draft"))
action("UCR-266", "client_strategy", args=bakery, first=lambda w, b: w.strategy("draft"),
       data=lambda w: {"action": "save", "version": w.it.pk, "revision": 0, "goals": "Novo objetivo"},
       done=lambda w: StrategyVersion.objects.filter(content__goals="Novo objetivo").exists())
action("UCR-267", "client_strategy", args=bakery, first=lambda w, b: w.strategy("draft"),
       data=lambda w: {"action": "send", "version": w.it.pk, "revision": 0, "goals": "Vender",
                       "value_proposition": "Pão", "instagram": "Reels", "pillars": "Receitas"},
       done=strategy_is("sent"))
action("UCR-268", "client_strategy", args=bakery, first=lambda w, b: w.strategy("sent"),
       data=lambda w: {"action": "record", "version": w.it.pk, "answer": "approve", "name": "Rosa",
                       "evidence": "Reunião"},
       done=strategy_is("approved"))
page("UCR-269", "client_identity", args=bakery)
action("UCR-270", "client_identity", args=bakery,
       first=lambda w, b: IdentityVersion.objects.create(organization=w.agency, client=w.bakery, number=1),
       data=lambda w: {"action": "save", "version": w.it.pk, "revision": 0, "keep": "O nome"},
       done=lambda w: IdentityVersion.objects.filter(content__keep="O nome").exists())
page("UCR-271", "client_seasonal", args=bakery)
action("UCR-272", "client_seasonal", args=bakery, data=lambda w: {"action": "segments", "segment": ["food"]},
       done=lambda w: SeasonalProfile.objects.filter(segments=["food"]).exists())
action("UCR-273", "client_seasonal", args=bakery,
       data=lambda w: {"action": "pick", "key": "christmas", "year": w.now.year + 1},
       done=lambda w: SeasonalPick.objects.filter(key="christmas").exists())
action("UCR-274", "client_seasonal", args=bakery, first=lambda w, b: w.seasonal_pick(),
       data=lambda w: {"action": "tasks", "row": w.it.pk},
       done=lambda w: Task.objects.filter(title__contains="Festa").exists())
page("UCR-275", "seasonal_dates")
action("UCR-276", "seasonal_dates",
       data=lambda w: {"action": "lead", "planning": 9, "shooting": 8, "design": 7, "review": 6, "approval": 5},
       done=lambda w: SeasonalLeadTime.objects.filter(planning=9).exists())
action("UCR-277", "seasonal_dates",
       data=lambda w: {"action": "add", "name": "Feira", "day": day(w, 9), "source": "Prefeitura"},
       done=lambda w: AgencyDate.objects.filter(name="Feira").exists())
page("UCR-278", "client_month_plan", args=bakery)
action("UCR-279", "client_month_plan", args=bakery, first=lambda w, b: w.strategy("approved"),
       data=lambda w: {"action": "create", "starts_on": day(w, 2), "post_time": "10:00", "per_week": 2,
                       "formats": ["instagram:reels"], "assignee": w.owner.user_id},
       done=lambda w: MonthPlan.objects.exists())
action("UCR-280", "client_month_plan", args=bakery, first=lambda w, b: w.month_plan(),
       data=lambda w: {"action": "approve", "plan": w.it.pk, "keep0": 1, "title0": "Do plano",
                       "day0": w.it.rows[0]["day"], "editorial": 1, "capacity": 1},
       done=lambda w: ContentItem.objects.filter(title="Do plano").exists())
page("UCR-223", "portal_strategy")
action("UCR-224", "portal_strategy", first=lambda w, b: w.strategy("sent"),
       data=lambda w: {"document": "strategy", "version": w.it.pk, "answer": "approve"}, done=strategy_is("approved"))

# Routes with no use case of their own, and why. Every other route must have a case (see test_by_role.py).
ROUTES_WITHOUT_A_CASE = {
    "transfer_clients": "for machines, with a token and off by default; tested in apps/transfer",
    "transfer_summary": "for machines, with a token and off by default; tested in apps/transfer",
    "transfer_export": "for machines, with a token and off by default; tested in apps/transfer",
    "transfer_import": "for machines, with a token and off by default; tested in apps/transfer",
    "email_image": "asked for by mail programs, open to everybody; tested in apps/emails",
    "logout": "ends the session; tested in apps/accounts",
    "website_language": "the language switch, open to everybody; tested in apps/accounts",
    "set_language": "the same switch, Django's own address",
    "account_activate": "needs the secret of the invitation email; tested in apps/accounts",
    "password_reset_done": "a message after UCR-011",
    "password_reset_confirm": "needs the secret of the email; tested in apps/accounts",
    "password_reset_complete": "a message after the reset",
    "mfa_verify": "the second step of the sign-in; tested in apps/accounts",
    "mfa_disable": "needs two-step sign-in on; tested in apps/accounts",
    "organization_switch": "only changes the company on screen; tested in apps/accounts",
    "organization_open": "how the platform administrator enters: done before every case of that kind of user",
    "organization_close": "leaves the company; tested in apps/accounts",
    "team_resend_activation": "needs a person who never signed in; tested in apps/accounts",
    "client_briefing": "an old address that goes to the X-ray",
    "focus_leave": "undoes UCR-118",
    "notification_open": "goes to the page of the notification; tested in apps/notifications",
    "task_list": "an old address that goes to the calendar",
    "finance_settings": "an old address that goes to the company settings",
}
