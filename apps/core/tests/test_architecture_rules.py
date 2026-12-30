"""The architecture rules that can be read from the code itself (ARC-001, ARC-002, ARC-004, ARC-011 to ARC-016).

A code review can miss an import; these tests do not. They look at the source files and the models, not at behaviour.
"""

import ast
import re
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.db import models
from django.test import SimpleTestCase

ROOT = Path(settings.BASE_DIR)
PRODUCTION = ROOT / "apps" / "production"


def imports_of(path):
    """The modules a file imports, with relative imports written in full."""
    package = path.relative_to(ROOT).with_suffix("").parts[:-1]
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(name.name for name in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = ".".join(package[: len(package) - node.level + 1]) if node.level else ""
            found.add(".".join(part for part in (base, node.module) if part))
    return found


def source_files(folder):
    return [
        path for path in folder.rglob("*.py") if not {"tests", "migrations", "__pycache__"} & set(path.parts)
    ]


def project_models():
    return [model for model in apps.get_models() if model.__module__.startswith("apps.")]


class LayerTests(SimpleTestCase):
    def assertImportsNothingFrom(self, folder, forbidden):
        broken = [
            f"{path.relative_to(ROOT).as_posix()} imports {name}"
            for path in source_files(folder)
            for name in imports_of(path)
            if re.match(forbidden, name)
        ]
        self.assertEqual(broken, [])

    # ARC-009, ARC-016: content has a state machine and approvals, so its rules stay out of Django.
    def test_the_domain_knows_nothing_about_django_or_the_outer_layers(self):
        self.assertImportsNothingFrom(
            PRODUCTION / "domain", r"django|apps\.production\.(application|adapters|models|views|composition)"
        )

    # ARC-011: use cases depend on the domain and on the ports.
    def test_the_use_cases_do_not_know_django_or_the_adapters(self):
        self.assertImportsNothingFrom(
            PRODUCTION / "application",
            r"django|apps\.production\.(adapters|models|views|composition)|apps\.\w+\.models",
        )

    # ARC-012, ARC-014: one file puts the real adapters into the use cases. (The read side may use the adapter's
    # row readers, ARC-015, but not the repository that writes.)
    def test_only_the_composition_root_wires_the_content_repository(self):
        users = {
            path.relative_to(ROOT).as_posix()
            for path in source_files(ROOT / "apps")
            if "DjangoContentRepository(" in path.read_text(encoding="utf-8")
        }
        self.assertEqual(users, {"apps/production/composition.py"})

    # ARC-013: the web layer asks a use case; it never writes a state or an approval itself.
    def test_views_never_write_a_state_or_an_approval(self):
        writes = re.compile(r"\.state\s*=[^=]|\.update\([^)]*\bstate=|Approval(\.objects)?(\.create)?\(")
        broken = [
            f"{path.relative_to(ROOT).as_posix()}: {line.strip()}"
            for path in source_files(ROOT / "apps")
            if path.name.endswith("views.py")
            for line in path.read_text(encoding="utf-8").splitlines()
            if writes.search(line)
        ]
        self.assertEqual(broken, [])


class TableTests(SimpleTestCase):
    # Tables that belong to a person or to the whole platform, not to one company.
    WITHOUT_ORGANIZATION = {
        "accounts.Organization", "accounts.User", "accounts.MFADevice", "accounts.LoginFailure",
        "core.ScheduledRun", "holidays.Holiday", "notifications.NotificationPreference",
    }

    # ARC-002, DAT-001, DAT-013: child rows carry the company too.
    def test_every_business_table_has_its_organization(self):
        without = {
            model._meta.label
            for model in project_models()
            if "organization" not in {field.name for field in model._meta.concrete_fields}
        }
        self.assertEqual(without, self.WITHOUT_ORGANIZATION)

    # FIN-009: money is exact.
    def test_no_table_stores_a_floating_point_number(self):
        floats = [
            f"{model._meta.label}.{field.name}"
            for model in project_models()
            for field in model._meta.concrete_fields
            if isinstance(field, models.FloatField)
        ]
        self.assertEqual(floats, [])


class SecretTests(SimpleTestCase):
    # ARC-004, SEC-005: secrets come from the environment. The local and test settings have throwaway values.
    def test_the_production_settings_have_no_secret_written_in_them(self):
        secret = re.compile(r"^\s*\w*(SECRET|PASSWORD|TOKEN|_KEY)\w*\s*=\s*[\"'][^\"']+[\"']", re.MULTILINE)
        text = (ROOT / "config" / "settings" / "base.py").read_text(encoding="utf-8")
        self.assertEqual([match.group(0).strip() for match in secret.finditer(text)], [])
