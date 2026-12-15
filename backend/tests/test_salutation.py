"""Anrede-Logik — muss grammatikalisch korrekt sein."""

import unittest

from app.services.salutation import build_salutation


class TestSalutation(unittest.TestCase):
    def test_male_gf(self):
        r = build_salutation(geschaeftsfuehrer="Max Mustermann")
        self.assertEqual(r.anrede, "Sehr geehrter Herr Mustermann")
        self.assertEqual(r.anrede_komma, "Sehr geehrter Herr Mustermann,")
        self.assertEqual(r.geschlecht, "male")

    def test_female_gf(self):
        r = build_salutation(geschaeftsfuehrer="Julia Meyer")
        self.assertEqual(r.anrede, "Sehr geehrte Frau Meyer")
        self.assertTrue(r.anrede.startswith("Sehr geehrte Frau"))
        self.assertEqual(r.geschlecht, "female")

    def test_plural_und(self):
        r = build_salutation(geschaeftsfuehrer="Max Mustermann und Julia Meyer")
        self.assertEqual(r.anrede, "Sehr geehrte Damen und Herren")
        self.assertEqual(r.geschlecht, "plural")

    def test_comma_name_list(self):
        r = build_salutation(geschaeftsfuehrer="Peter Schmidt, Anna Weber")
        self.assertEqual(r.anrede, "Sehr geehrte Damen und Herren")

    def test_nachname_komma_vorname(self):
        r = build_salutation(geschaeftsfuehrer="Mustermann, Max")
        self.assertEqual(r.anrede, "Sehr geehrter Herr Mustermann")

    def test_unknown_firstname_safe_fallback(self):
        r = build_salutation(geschaeftsfuehrer="Xyqvu Zbrtnk")
        self.assertEqual(r.anrede, "Sehr geehrte Damen und Herren")
        self.assertNotIn("geehrter Frau", r.anrede)
        self.assertNotIn("geehrte Herr", r.anrede)

    def test_empty_dhh(self):
        r = build_salutation()
        self.assertEqual(r.anrede, "Sehr geehrte Damen und Herren")

    def test_herr_prefix_stripped(self):
        r = build_salutation(geschaeftsfuehrer="Herr Thomas Wagner")
        self.assertEqual(r.anrede, "Sehr geehrter Herr Wagner")

    def test_frau_prefix(self):
        r = build_salutation(geschaeftsfuehrer="Frau Sabine Keller")
        self.assertEqual(r.anrede, "Sehr geehrte Frau Keller")

    def test_dr_title(self):
        r = build_salutation(geschaeftsfuehrer="Dr. Eva Müller")
        self.assertEqual(r.anrede, "Sehr geehrte Frau Müller")

    def test_no_wrong_gender_grammar(self):
        """geehrte + Herr oder geehrter + Frau darf nie vorkommen."""
        cases = [
            {"geschaeftsfuehrer": "Anna Schulz"},
            {"geschaeftsfuehrer": "Stefan Braun"},
            {"geschaeftsfuehrer": "Hans und Grete"},
            {"geschaeftsfuehrer": "Xy Zq"},
        ]
        for kw in cases:
            r = build_salutation(**kw)
            self.assertNotRegex(r.anrede, r"geehrte\s+Herr")
            self.assertNotRegex(r.anrede, r"geehrter\s+Frau")


if __name__ == "__main__":
    unittest.main()
