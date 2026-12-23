"""The client form hides what does not apply (UXC-06, UXC-07; CLI-018).

With "Allow approval without login" on, "Who must approve" is hidden. The link's validity days show only while
"Approval link expires" is on. The server already fixes the rule (CLI-018, form clean); this checks the script
that hides the rows. The server rule is tested in test_client_approval_section.py. A source check: the rendered
toggle still needs a browser check.
"""

from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[3]


class ClientFormTogglesTests(SimpleTestCase):
    def script(self):
        return (ROOT / "web/static/js/app.js").read_text(encoding="utf-8")

    def test_approval_without_login_hides_who_must_approve(self):
        script = self.script()

        self.assertIn("[name=\"approval_without_login\"]", script)
        self.assertIn("oneApprovalOnly", script)
        self.assertIn("modeRow.hidden = !required.checked || oneApprovalOnly", script)

    def test_the_validity_days_follow_the_expiry_switch(self):
        script = self.script()

        self.assertIn("[name=\"link_expires\"]", script)
        self.assertIn("validDaysRow.hidden = !expires.checked", script)
