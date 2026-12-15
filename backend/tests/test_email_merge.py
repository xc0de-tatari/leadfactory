"""Platzhalter-Auflösung für Outreach-Mails."""

import unittest
from types import SimpleNamespace

from app.services.email_merge import merge_email_parts, merge_template, sender_merge_dict


class TestEmailMerge(unittest.TestCase):
    def test_sender_merge_dict(self):
        sender = SimpleNamespace(from_name="Hans Meier", from_email="hans@leadfactory.de")
        self.assertEqual(
            sender_merge_dict(sender),
            {"absender_name": "Hans Meier", "absender_email": "hans@leadfactory.de"},
        )
        self.assertEqual(
            sender_merge_dict(None),
            {"absender_name": "", "absender_email": ""},
        )

    def test_merge_template_absender(self):
        ctx = {"absender_name": "Matthias Müller", "absender_email": "matthias@firma.de"}
        html = "<p>Mit freundlichen Grüßen<br>{{absender_name}}<br>{{absender_email}}</p>"
        out = merge_template(html, ctx)
        self.assertIn("Matthias Müller", out)
        self.assertIn("matthias@firma.de", out)
        self.assertNotIn("{{absender_name}}", out)

    def test_merge_email_parts_with_sender(self):
        lead = SimpleNamespace(
            company_name="Muster GmbH",
            city="Berlin",
            bundesland="Berlin",
            contact_email="info@muster.de",
            email=None,
            website="https://muster.de",
            geschaeftsfuehrer="Max Mustermann",
            phone="+49 30 123",
        )
        sender = SimpleNamespace(from_name="Hans Meier", from_email="hans@leadfactory.de")
        _, html, _, ctx, _ = merge_email_parts(
            "An {{firma}}",
            "<p>{{absender_name}} / {{absender_email}}</p>",
            None,
            lead,
            sender=sender,
        )
        self.assertEqual(ctx["absender_name"], "Hans Meier")
        self.assertEqual(ctx["absender_email"], "hans@leadfactory.de")
        self.assertIn("Hans Meier", html)
        self.assertIn("hans@leadfactory.de", html)


if __name__ == "__main__":
    unittest.main()
