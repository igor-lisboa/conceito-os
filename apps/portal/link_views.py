"""The approval link pages (POR-013 to POR-018, POR-021, POR-023, SEC-019, SEC-022; DLV-041 to DLV-043).

No sign-in. Every visit and every action counts against two limits (SEC-022): per network address and per
link. A rate-limited visit gets the 429 page whatever the token is. An unknown, revoked, expired or archived
link gets the same friendly page (POR-021), which says nothing about which of the four it is.

When the client's "Allow approval without login" is off, the link shows no content: it asks the person to
sign in (POR-023). When it is on, the link shows the review page and takes decisions with the typed name
(POR-015, POR-016). Every valid opening is recorded (POR-017, SEC-021).
"""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext
from django.views import View

from apps.accounts import throttle
from apps.core.exceptions import DomainError, NotFound
from apps.core.http import client_address, translated_message
from apps.production.comments import add_chat_message, chat_messages
from apps.production.queries import visible_content

from . import links, review
from .forms import LinkDecisionForm
from .general_chat import add_general_message, general_messages

# Visits and actions per network address and per link, in one 15-minute window (SEC-022).
# PROPOSAL: the numbers are to check with the load test (NFR-032).
LIMIT_PER_ADDRESS = 60
LIMIT_PER_LINK = 300

PAGE_INVALID = "portal/link_invalid.html"
PAGE_LIMITED = "portal/link_limited.html"
PAGE_SIGNIN = "portal/link_signin.html"
PAGE_REVIEW = "portal/review.html"


def _is_limited(address, token):
    return throttle.is_over("link-address", address, LIMIT_PER_ADDRESS) or throttle.is_over(
        "link-token", token, LIMIT_PER_LINK
    )


def _count(address, token):
    throttle.count_hit("link-address", address)
    throttle.count_hit("link-token", token)  # the throttle keeps only a hash of it


def _secured(response):
    # SEC-022: the token must not leak through the Referer, and the page is not indexed or cached.
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex"
    response["Cache-Control"] = "no-store"
    return response


def _review_context(request, link, token, *, failed=None):
    page = review.review_page(
        review.link_actor(link),
        link.organization,
        tab=request.GET.get("tab", review.TAB_WAITING),
        view=request.GET.get("view", review.VIEW_LIST),
        network=request.GET.get("network", ""),
        failed=failed,
    )
    return {"page": page, "organization": link.organization, "link_token": token}


class LinkReviewView(View):
    http_method_names = ["get"]

    def get(self, request, token):
        address = client_address(request)
        if _is_limited(address, token):
            return _secured(render(request, PAGE_LIMITED, status=429))
        _count(address, token)
        link = links.find_valid_link(token)
        if link is None:
            return _secured(render(request, PAGE_INVALID, status=404))
        links.record_access(link, address=address, user_agent=request.META.get("HTTP_USER_AGENT", ""))
        if not link.client.approval_without_login:
            return _secured(render(request, PAGE_SIGNIN, {"link_token": token}))
        return _secured(render(request, PAGE_REVIEW, _review_context(request, link, token)))


class LinkDecideView(View):
    """A decision through the link (DLV-043). Refused unless the client allows approval without login."""

    http_method_names = ["post"]

    def post(self, request, token, pk):
        address = client_address(request)
        if _is_limited(address, token):
            return _secured(render(request, PAGE_LIMITED, status=429))
        _count(address, token)
        link = links.find_valid_link(token)
        if link is None:
            return _secured(render(request, PAGE_INVALID, status=404))
        if not link.client.approval_without_login:
            return _secured(render(request, PAGE_SIGNIN, {"link_token": token}, status=403))

        form = LinkDecisionForm(request.POST)
        comment = request.POST.get("comment", "")
        typed_name = request.POST.get("typed_name", "")
        if not form.is_valid():
            failed = {"id": str(pk), "comment": comment, "typed_name": typed_name,
                      "message": gettext("Type your name and choose approve or request changes.")}
            return _secured(render(request, PAGE_REVIEW, _review_context(request, link, token, failed=failed),
                                   status=400))
        try:
            review.decide(
                review.link_actor(link), pk,
                approve=form.cleaned_data["decision"] == "approve",
                comment=comment, link=link, typed_name=typed_name,
                ip_address=address, user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )
        except (DomainError, NotFound) as error:
            # A post the link's client cannot see is "not found" (SEC-017, POR-018), as on the review page.
            if isinstance(error, DomainError):
                message = translated_message(error)
            else:
                message = gettext("This post is not available.")
            failed = {"id": str(pk), "comment": comment, "typed_name": typed_name, "message": message}
            return _secured(render(request, PAGE_REVIEW, _review_context(request, link, token, failed=failed),
                                   status=400))
        messages.success(request, gettext("Thank you! Your decision was recorded."))
        return _secured(redirect(reverse("approval_link_page", args=[token])))


class LinkChatView(View):
    """A message in the post chat through the link (POR-024, POR-025). It needs the typed name."""

    http_method_names = ["post"]

    def post(self, request, token, pk):
        address = client_address(request)
        if _is_limited(address, token):
            return _secured(render(request, PAGE_LIMITED, status=429))
        _count(address, token)
        link = links.find_valid_link(token)
        if link is None:
            return _secured(render(request, PAGE_INVALID, status=404))
        if not link.client.approval_without_login:
            return _secured(render(request, PAGE_SIGNIN, {"link_token": token}, status=403))

        body = request.POST.get("body", "").strip()
        typed_name = request.POST.get("typed_name", "").strip()
        content = visible_content(review.link_actor(link)).filter(pk=pk).first()
        if not typed_name:
            error = gettext("Type your name to send a message.")
        elif not body or len(body) > 2000:
            error = gettext("Write a comment of up to 2000 characters.")
        elif content is None:
            # A post the link's client cannot see is "not found" (SEC-017, POR-018).
            error = gettext("This post is not available.")
        else:
            add_chat_message(content, body, typed_name=typed_name, approval_link=link)
            messages.success(request, gettext("Message sent."))
            return _secured(redirect(reverse("approval_link_page", args=[token])))
        failed = {"chat_id": str(pk), "chat_body": body, "chat_typed_name": typed_name, "message": error}
        return _secured(render(request, PAGE_REVIEW, _review_context(request, link, token, failed=failed),
                               status=400))


class LinkChatThreadView(View):
    """The post chat as a fragment, read every few seconds (DLV-046). Reading does not count as a visit (G-84)."""

    http_method_names = ["get"]

    def get(self, request, token, pk):
        address = client_address(request)
        if _is_limited(address, token):
            return _secured(render(request, PAGE_LIMITED, status=429))
        link = links.find_valid_link(token)
        if link is None:
            return _secured(render(request, PAGE_INVALID, status=404))
        if not link.client.approval_without_login:
            return _secured(render(request, PAGE_SIGNIN, {"link_token": token}, status=403))
        content = visible_content(review.link_actor(link)).filter(pk=pk).first()
        if content is None:
            return _secured(render(request, PAGE_INVALID, status=404))
        return _secured(render(request, "components/chat_thread.html",
                               {"thread_messages": chat_messages(content)}))


class LinkGeneralChatView(View):
    """A message in the client's general chat through the link (POR-024, POR-025). It needs the typed name."""

    http_method_names = ["post"]

    def post(self, request, token, pk):
        address = client_address(request)
        if _is_limited(address, token):
            return _secured(render(request, PAGE_LIMITED, status=429))
        _count(address, token)
        link = links.find_valid_link(token)
        if link is None:
            return _secured(render(request, PAGE_INVALID, status=404))
        if not link.client.approval_without_login:
            return _secured(render(request, PAGE_SIGNIN, {"link_token": token}, status=403))
        if pk != link.client_id:
            # Another client's general chat is "not found" for this link (SEC-017).
            return _secured(render(request, PAGE_INVALID, status=404))

        body = request.POST.get("body", "").strip()
        typed_name = request.POST.get("typed_name", "").strip()
        if not typed_name:
            error = gettext("Type your name to send a message.")
        elif not body or len(body) > 2000:
            error = gettext("Write a comment of up to 2000 characters.")
        else:
            add_general_message(link.client, body, typed_name=typed_name, approval_link=link)
            messages.success(request, gettext("Message sent."))
            return _secured(redirect(reverse("approval_link_page", args=[token])))
        failed = {"general_id": str(pk), "general_body": body, "general_typed_name": typed_name, "message": error}
        return _secured(render(request, PAGE_REVIEW, _review_context(request, link, token, failed=failed),
                               status=400))


class LinkGeneralChatThreadView(View):
    """The general chat as a fragment, read every few seconds. Reading does not count as a visit (G-84)."""

    http_method_names = ["get"]

    def get(self, request, token, pk):
        address = client_address(request)
        if _is_limited(address, token):
            return _secured(render(request, PAGE_LIMITED, status=429))
        link = links.find_valid_link(token)
        if link is None:
            return _secured(render(request, PAGE_INVALID, status=404))
        if not link.client.approval_without_login:
            return _secured(render(request, PAGE_SIGNIN, {"link_token": token}, status=403))
        if pk != link.client_id:
            return _secured(render(request, PAGE_INVALID, status=404))
        return _secured(render(request, "components/chat_thread.html",
                               {"thread_messages": general_messages(link.client)}))
