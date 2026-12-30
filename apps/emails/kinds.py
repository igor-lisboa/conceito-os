from django.utils.translation import gettext_lazy as _

from apps.notifications.models import KIND_LABELS

ACCOUNT_KINDS = {
    "welcome": _("Welcome"),
    "activation": _("Invitation to set a password"),
    "password_reset": _("New password"),
}


def kind_label(kind):
    return ACCOUNT_KINDS.get(kind) or KIND_LABELS.get(kind, kind)
