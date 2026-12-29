from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.utils.translation import gettext

from apps.core.exceptions import DomainError, Forbidden, NotFound


def translated_message(error):
    """The user-facing text of a DomainError, in the active language."""
    params = {
        name: gettext(value) if isinstance(value, str) else value
        for name, value in error.params.items()
    }
    return gettext(error.message).format(**params)


def action_error(action):
    """Run one application action. Returns "" when it worked, or the translated reason it was refused.

    Forbidden becomes HTTP 403 and NotFound becomes HTTP 404.
    """
    try:
        action()
    except Forbidden as error:
        raise PermissionDenied(str(error)) from error
    except NotFound:
        raise Http404("Not found.") from None
    except DomainError as error:
        return translated_message(error)
    return ""


def run_action(request, action, success_message=None):
    """Run one application action from a view and tell the user the result (see `action_error`).

    A refusal is a message to the user, nothing is lost. Returns True when the action succeeded.
    """
    error = action_error(action)
    if error:
        messages.error(request, error)
        return False

    if success_message:
        messages.success(request, gettext(success_message))
    return True


def client_address(request):
    """The network address of the person making the request.

    Behind Vercel the first address in X-Forwarded-For is the client's (SEC-008, SEC-022).
    """
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


def json_download(data, filename):
    """A JSON file the browser saves. It holds personal data, so no cache may keep a copy (SEC-009)."""
    response = JsonResponse(data, json_dumps_params={"indent": 2, "ensure_ascii": False})
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response
