"""The form renderer: Django's own form templates, with the project's overrides in front (DLV-082).

Our override web/templates/django/forms/errors/list/ul.html adds role="alert" to field and form errors, so a
screen reader announces them. Every other form template is Django's default.
"""

from pathlib import Path

import django.forms
from django.conf import settings
from django.forms.renderers import DjangoTemplates
from django.utils.functional import cached_property


class ProjectFormRenderer(DjangoTemplates):
    @cached_property
    def engine(self):
        return self.backend({
            "APP_DIRS": True,
            "DIRS": [
                Path(settings.BASE_DIR) / "web" / "templates",
                Path(django.forms.__file__).parent / "templates",
            ],
            "NAME": "project_forms",
            "OPTIONS": {},
        })
