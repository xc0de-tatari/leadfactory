"""Datenbank-Shop — Branchen-Matching."""

import unittest

from app.billing.shop_industries import shop_db_industry_values, shop_industry_match_terms


class TestDatabaseShop(unittest.TestCase):
    def test_handwerk_expands_to_group(self):
        terms = shop_industry_match_terms("Handwerk")
        self.assertIn("Handwerk", terms)
        self.assertIn("Elektriker", terms)
        self.assertGreater(len(terms), 10)

    def test_bau_alias_expands_group(self):
        terms = shop_industry_match_terms("Bau")
        self.assertIn("Bauunternehmen", terms)
        self.assertIn("Maurer", terms)

    def test_logistik_maps_to_transport_db(self):
        self.assertIsNotNone(shop_db_industry_values("Logistik"))
        self.assertIn("Transport", shop_db_industry_values("Logistik"))

    def test_logistik_match_includes_transport_terms(self):
        terms = shop_industry_match_terms("Logistik")
        self.assertIn("Transport", terms)

    def test_installateur_stays_exact(self):
        terms = shop_industry_match_terms("Installateur")
        self.assertEqual(terms, ["Installateur"])

    def test_handwerk_excludes_transport_from_other_branches(self):
        from app.billing.shop_industries import shop_exclude_industries_for_selection

        excluded = shop_exclude_industries_for_selection("Elektriker")
        self.assertIn("Transport", excluded)
        self.assertNotIn("Transport", shop_exclude_industries_for_selection("Logistik"))


if __name__ == "__main__":
    unittest.main()
