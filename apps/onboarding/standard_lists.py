"""The standard steps every agency starts with (ONB-013, D-81)."""

from django.utils.translation import gettext_noop

from .models import ChecklistArea, ChecklistKind

# Titles are English identifiers, translated when shown.
DEFAULT_STEPS = {
    ChecklistKind.ONBOARDING: {
        ChecklistArea.ADMINISTRATIVE: [
            gettext_noop("Contract signed"),
            gettext_noop("Briefing received"),
            gettext_noop("Client registered"),
        ],
        ChecklistArea.FINANCIAL: [
            gettext_noop("Invoice (NF) data collected"),
            gettext_noop("Fee entered in finance"),
            gettext_noop("First payment set up"),
        ],
        ChecklistArea.CLIENT_SERVICE: [
            gettext_noop("Kickoff meeting"),
            gettext_noop("WhatsApp group created"),
            gettext_noop("Social network access requested"),
            gettext_noop("Meta Business Suite access requested"),
        ],
        ChecklistArea.OPERATIONAL: [
            gettext_noop("First content plan created"),
            gettext_noop("Visual identity mapped"),
            gettext_noop("Accesses granted"),
        ],
    },
    ChecklistKind.OFFBOARDING: {
        ChecklistArea.ADMINISTRATIVE: [
            gettext_noop("Termination signed"),
            gettext_noop("End date set"),
        ],
        ChecklistArea.FINANCIAL: [
            gettext_noop("Financial items settled"),
            gettext_noop("Last invoice issued"),
        ],
        ChecklistArea.CLIENT_SERVICE: [
            gettext_noop("Closing meeting held"),
            gettext_noop("Final feedback collected"),
        ],
        ChecklistArea.OPERATIONAL: [
            gettext_noop("Social network access returned or removed"),
            gettext_noop("Files delivered to the client"),
            gettext_noop("Accesses removed"),
        ],
    },
}
