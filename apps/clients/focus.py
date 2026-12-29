"""Focus mode: the whole platform on one client (NAV-026, D-173).

A person who sees more than one client can choose one in the top bar. From then on every page with a client filter
opens with that client in its address, so the filter is visible, and it stays when the person leaves focus mode.
A person who sees only one client is always on that client and gets no selector.

The choice is only a filter kept in the session: it never gives access. The client is looked up among the clients
the person may see on every request (SEC-017).
"""

from urllib.parse import urlsplit

from django.contrib import messages
from django.http import Http404, QueryDict
from django.shortcuts import redirect
from django.utils.functional import cached_property
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext
from django.views import View

from apps.accounts.mixins import CapabilityRequiredMixin
from apps.accounts.permissions import Capability
from apps.accounts.roles import Role

from .queries import pick, visible_clients

SESSION_KEY = "focus_clients"  # {organization id: client id}

# Pages with a client filter: in focus mode they always open on the focus client.
FILTERED_PAGES = {
    "home", "client_list", "content_list", "content_calendar", "content_board", "team_approvals",
    "boosts_list", "report", "onboarding", "brand_xray", "audit_log",
}
# Pages that show nothing before a client is chosen: a person with only one client gets that one filled in.
CLIENT_FIRST_PAGES = {"report", "onboarding", "audit_log"}
# New-item forms: the client comes filled in, and can still be changed.
FORM_PAGES = {"content_create", "task_create", "boosts_create", "metric_entry"}
# A task made from one of these takes its client from it (D-167).
LINKED_FROM = {"content", "boost", "xray_item", "lead"}
AGENCY = "agency"  # the calendar of the agency's own tasks, which have no client


class Focus:
    """The focus client of one request. Read in templates as `request.focus`. Nothing is queried until it is used."""

    def __init__(self, request):
        self.request = request
        self.membership = getattr(request, "membership", None)

    @cached_property
    def clients(self):
        """The clients the person can choose from. The end client has none: focus mode is for the team."""
        if self.membership is None or self.membership.role == Role.CLIENT:
            return []
        return list(visible_clients(self.membership).order_by("name").distinct())

    @property
    def can_choose(self):
        return len(self.clients) > 1

    @cached_property
    def chosen(self):
        """The client the person put in focus, or None."""
        if self.membership is None:
            return None
        pk = self.request.session.get(SESSION_KEY, {}).get(str(self.membership.organization_id))
        if not pk or not self.can_choose:
            return None
        return next((client for client in self.clients if str(client.pk) == pk), None)

    @property
    def client(self):
        """The client in focus: the chosen one, or the only one this person sees."""
        if self.chosen:
            return self.chosen
        return self.clients[0] if len(self.clients) == 1 else None

    def remember(self, client):
        choices = dict(self.request.session.get(SESSION_KEY, {}))
        choices.pop(str(self.membership.organization_id), None)
        if client is not None:
            choices[str(self.membership.organization_id)] = str(client.pk)
        self.request.session[SESSION_KEY] = choices


class FocusMiddleware:
    """Sets request.focus, and puts the focus client in the address of the pages that filter by client."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.focus = Focus(request)
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        route = request.resolver_match.url_name
        if request.method != "GET" or request.membership is None:
            return None
        if route in FILTERED_PAGES and request.focus.chosen:
            return self._open_on_focus_client(request, route)
        fills = route in FORM_PAGES or (route in CLIENT_FIRST_PAGES and not request.focus.chosen)
        if fills and "client" not in request.GET and not LINKED_FROM & set(request.GET) and request.focus.client:
            request.GET = request.GET.copy()
            request.GET["client"] = str(request.focus.client.pk)
        return None

    @staticmethod
    def _open_on_focus_client(request, route):
        client = request.focus.chosen
        asked = request.GET.get("client", "")
        if asked == str(client.pk):
            return None
        if route == "content_calendar" and (asked == AGENCY or request.GET.get("lead")):
            return None
        if asked:
            messages.info(
                request,
                gettext("Focus mode is on, so this page shows only %(name)s. Leave focus mode to see another client.")
                % {"name": client.name},
            )
        query = request.GET.copy()
        query["client"] = str(client.pk)
        return redirect(f"{request.path}?{query.urlencode()}")


def _next_page(request, *, without=()):
    """The page to go back to, when it is a page of this site; otherwise the home page."""
    target = request.POST.get("next", "")
    if not target or not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect("home")
    parts = urlsplit(target)
    query = QueryDict(parts.query, mutable=True)
    for name in without:
        query.pop(name, None)
    return redirect(f"{parts.path}?{query.urlencode()}" if query else parts.path)


class FocusStartView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request):
        client = pick(visible_clients(request.membership), request.POST.get("client"))
        if client is None:
            raise Http404("Client not found.")
        request.focus.remember(client)
        messages.success(request, gettext("Focus mode is on: %(name)s.") % {"name": client.name})
        # The page opens again with the new client; a campaign or lead filter belongs to the old one.
        return _next_page(request, without=("client", "campaign", "lead", "page"))


class FocusLeaveView(CapabilityRequiredMixin, View):
    required_capability = Capability.ACCESS_INTERNAL
    http_method_names = ["post"]

    def post(self, request):
        request.focus.remember(None)
        messages.success(request, gettext("Focus mode is off. The filters of this page were kept."))
        return _next_page(request)
