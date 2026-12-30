import base64

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.utils.translation import gettext
from django.views.decorators.cache import never_cache
from django.views.generic import ListView, TemplateView, View

from apps.accounts.admin_view import is_platform_admin
from apps.core.http import client_address, run_action
from apps.core.pagination import LIST_PAGE_SIZE, paged

from .forms import EmailFilterForm
from .kinds import kind_label
from .models import Email, EmailOpen
from .services import SECRET_MARK, record_view, resend

ONE_PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
MAX_OPENS_KEPT = 200  # PROPOSAL: the address is public, so one email cannot fill the table
PRIVATE_HEADERS = ("cookie", "authorization", "token", "signature", "secret", "x-vercel-sc-")


def _list_query(request):
    """The filters and the page of the list the administrator came from, so the way back keeps them."""
    query = request.GET.copy()
    for name in ("attempts", "opens"):  # the pages of the detail's own tables
        query.pop(name, None)
    return query.urlencode()


def _only_to_read(html):
    """A click on a link of the preview does nothing: the frame may not open windows (NTF-020)."""
    return html.replace("<head>", '<head><base target="_blank">', 1)


class PlatformAdminMixin(LoginRequiredMixin):
    """Nobody but the platform administrator, not even a company's owner (NTF-020)."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not is_platform_admin(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class EmailListView(PlatformAdminMixin, ListView):
    template_name = "platform/email_list.html"
    context_object_name = "emails"
    paginate_by = LIST_PAGE_SIZE

    def get_queryset(self):
        self.filters = EmailFilterForm(self.request.GET)
        emails = Email.objects.select_related("organization").annotate(open_count=Count("opens")).order_by(
            "-created_at", "-id")
        if not self.filters.is_valid():
            return emails.none()
        chosen = self.filters.cleaned_data
        if chosen["search"]:
            emails = emails.filter(Q(to__icontains=chosen["search"]) | Q(subject__icontains=chosen["search"]))
        if chosen["company"]:
            emails = emails.filter(organization=chosen["company"])
        if chosen["status"]:
            emails = emails.filter(status=chosen["status"])
        if chosen["opened"]:
            opened = Exists(EmailOpen.objects.filter(email=OuterRef("pk")))
            emails = emails.filter(opened if chosen["opened"] == "yes" else ~opened)
        return emails

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for email in context["emails"]:
            email.kind_label = kind_label(email.kind)
        filtering = any(self.request.GET.get(name) for name in self.filters.fields)
        return {**context, "filters": self.filters, "filtering": filtering}


class EmailDetailView(PlatformAdminMixin, TemplateView):
    template_name = "platform/email_detail.html"

    def get_context_data(self, **kwargs):
        email = get_object_or_404(Email.objects.select_related("organization", "recipient"), pk=self.kwargs["pk"])
        record_view(self.request.user, email)
        hidden = gettext("[personal link, not stored]")
        attempts = email.attempts.select_related("asked_by")
        return super().get_context_data(
            email=email, kind_label=kind_label(email.kind), html=_only_to_read(email.html.replace(SECRET_MARK, hidden)),
            list_query=_list_query(self.request),
            attempts=paged(self.request, attempts, "attempts"), last_attempt=attempts.first(),
            opens=paged(self.request, email.opens.all(), "opens"), max_opens=MAX_OPENS_KEPT, **kwargs)


class EmailResendView(PlatformAdminMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        email = get_object_or_404(Email, pk=pk)
        sent = []
        if run_action(request, lambda: sent.append(resend(request.user, email))):
            if sent[0]:
                messages.success(request, gettext("Email sent again."))
            else:
                messages.error(request, gettext("The email was not sent. The reason is in the history below."))
        back = _list_query(request)
        return redirect(f"{reverse('email_detail', args=[pk])}{'?' if back else ''}{back}")


@method_decorator(never_cache, name="dispatch")
class EmailImageView(View):
    """The invisible image inside each email (NTF-021). Open to everybody: a mail program has no session.

    The answer is the same for an unknown address, so it says nothing about which emails exist.
    """

    http_method_names = ["get"]

    def get(self, request, pk):
        email = Email.objects.filter(pk=pk).exclude(text="").first()  # a removed person is not followed
        if email and email.opens.count() < MAX_OPENS_KEPT:
            headers = {
                name[:60]: value[:500]
                for name, value in list(request.headers.items())[:40]
                if not any(private in name.lower() for private in PRIVATE_HEADERS)
            }
            EmailOpen.objects.create(
                organization=email.organization, email=email, address=client_address(request)[:64],
                device=request.headers.get("User-Agent", "")[:500], headers=headers)
        return HttpResponse(ONE_PIXEL, content_type="image/png")
