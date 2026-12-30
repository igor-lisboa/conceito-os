"""Shared desktop/mobile navigation, using the same capabilities as the views."""

from django.urls import reverse
from django.utils.translation import gettext as _

from apps.accounts.permissions import Capability, has_capability
from apps.accounts.roles import Role

# The phone bar of the client portal; the other sections are under "More" (NAV-023).
PORTAL_PHONE_BAR = ("portal_list", "portal_calendar", "portal_files", "portal_contact")


def navigation(request):
    membership = getattr(request, "membership", None)
    if membership is None:
        return {}

    def item(route, label, icon, prefix=None):
        url = reverse(route)
        return {"route": route, "url": url, "label": label, "icon": icon,
                "active": request.path.startswith(prefix or url)}

    person_links = []
    if membership.role == Role.CLIENT:
        work = [item("portal_list", _("Approvals"), "check", "/portal/"),
                item("portal_calendar", _("Calendar"), "calendar"),
                item("portal_results", _("Results"), "chart"),
                item("portal_briefing", _("Briefing"), "list"),
                item("portal_strategy", _("Strategy"), "trend"),
                item("portal_files", _("Files"), "folder"),
                item("portal_contact", _("Contact"), "mail")]
        # Portal detail/approval pages share the list entry; other sections are separate.
        work[0]["active"] = request.path == work[0]["url"] or (
            request.path.startswith("/portal/") and not any(i["active"] for i in work[1:]))
        groups = [{"label": _("Client space"), "items": work}]
        mobile = [i for i in work if i["route"] in PORTAL_PHONE_BAR]
    else:
        # NAV-021: one flat list in this order, showing only built items the person may open.
        home = item("home", _("Home"), "home")
        clients = item("client_list", _("Clients"), "users")
        # D-133: the Agenda is the calendar (tasks and posts on their dates); one item, one page.
        calendar = item("content_calendar", _("Agenda"), "calendar")
        items = [home, clients]
        if has_capability(membership, Capability.MANAGE_CRM):
            items.append(item("lead_board", _("CRM"), "trend", "/crm/"))
        # NAV-021 order: Finance after CRM; Boosts before Reports. Shown only to people the backend lets in.
        if has_capability(membership, Capability.MANAGE_FINANCE):
            items.append(item("finance_entries", _("Finance"), "chart", "/finance/"))
        if has_capability(membership, Capability.MANAGE_TEAM):
            items.append(item("team_list", _("Team"), "users", "/accounts/team/"))
        # Brand X-ray is not in the menu: it opens from a client's page (Igor, 2026-12-28).
        # The list, a post and its forms belong to the board: the menu shows where the person is.
        board = item("content_board", _("Board"), "board", "/content/")
        board["active"] = board["active"] and not calendar["active"]
        items += [board,
                  item("team_approvals", _("Approvals"), "check"),
                  calendar]
        if has_capability(membership, Capability.MANAGE_BOOSTS):
            items.append(item("boosts_list", _("Boosts"), "boost", "/boosts/"))  # UXC-55: its own icon
        if has_capability(membership, Capability.READ_REPORTS):
            items.append(item("report", _("Reports"), "chart"))
        groups = [{"label": None, "items": items}]
        # NAV-022: settings and the audit log sit in the person menu, not in the list.
        if has_capability(membership, Capability.MANAGE_TEAM):
            person_links.append(item("organization_settings", _("Settings"), "settings"))
        if has_capability(membership, Capability.VIEW_AUDIT):
            person_links.append(item("audit_log", _("Audit log"), "shield"))
        # NAV-023: phone bottom bar Home, Clients, Calendar, Agenda; "More" opens the full list.
        mobile = [home, clients, calendar]

    utility_labels = {
        "account": _("Account"), "mfa_setup": _("Security"),
        "mfa_verify": _("Security"), "notification_list": _("Notifications"),
        "task_create": _("Agenda"), "task_edit": _("Agenda"), "task_deleted": _("Agenda"),
        "my_hours": _("Agenda"), "seasonal_dates": _("Agenda"),
        "brand_xray": _("Clients"),
        "onboarding": _("Onboarding"), "onboarding_standard": _("Onboarding"),
        "notification_settings": _("Notifications"),
        "organization_list": _("Companies"), "organization_create": _("Companies"),
        "email_list": _("Emails sent"), "email_detail": _("Emails sent"),
    }
    route_name = request.resolver_match.url_name if request.resolver_match else ""
    entries = [i for g in groups for i in g["items"]] + person_links
    current = next((i["label"] for i in entries if i["active"]),
                   utility_labels.get(route_name, _("Workspace")))
    return {"navigation_groups": groups, "mobile_navigation": mobile, "current_section": current,
            "more_is_current": bool(entries) and not any(i["active"] for i in mobile),
            "person_links": person_links}
