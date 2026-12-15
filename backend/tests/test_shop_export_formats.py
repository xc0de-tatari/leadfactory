import io
import json
import unittest
from openpyxl import load_workbook
from app.services.shop_export_service import shop_export_bytes

class ExportFormats(unittest.TestCase):
    def test_json_preserves_unicode_and_schema(self):
        rows = [{"Firma": "Müller", "PLZ": "01067"}]
        data, mime = shop_export_bytes(rows, "json")
        self.assertEqual(json.loads(data), rows)
        self.assertEqual(mime, "application/json")

    def test_excel_keeps_postcode_and_neutralizes_formula(self):
        data, _ = shop_export_bytes([{"Firma": "=HYPERLINK(\"x\")", "PLZ": "01067"}], "xlsx")
        book = load_workbook(io.BytesIO(data))
        self.assertEqual(book.active.cell(2, 2).value, "01067")
        self.assertEqual(book.active.cell(2, 1).data_type, "s")
        self.assertTrue(book.active.cell(2, 1).value.startswith("'="))
