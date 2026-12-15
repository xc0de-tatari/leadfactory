"""Immutable, tier-specific public shop exports; never expose CRM/internal fields."""
import csv
import io
import json

BASE_FIELDS = {
    "Firma": "company_name", "Telefon": "phone", "Website": "website",
    "Straße": "street", "PLZ": "postal_code", "Stadt": "city",
    "Bundesland": "bundesland", "Land": "country", "Branche": "industry",
}


def snapshot_row(lead, tier):
    row = {label: getattr(lead, attr, None) or "" for label, attr in BASE_FIELDS.items()}
    if tier in ("email", "premium"):
        row["E-Mail"] = (lead.email or "").strip() or (lead.contact_email or "").strip()
    if tier == "premium":
        row["GF"] = lead.geschaeftsfuehrer or ""
    return row


def safe_cell(value):
    text = str(value or "")
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")):
        return "'" + text
    return text


async def stream_shop_csv(rows):
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    # UTF-8 BOM makes German umlauts reliable when opening directly in Excel.
    yield "\ufeff"
    fields = list(rows[0])
    writer.writerow(fields)
    yield buf.getvalue()
    for row in rows:
        buf.seek(0)
        buf.truncate(0)
        writer.writerow([safe_cell(row.get(field)) for field in fields])
        yield buf.getvalue()


def shop_export_bytes(rows, export_format):
    if export_format == "json":
        return json.dumps(rows, ensure_ascii=False).encode("utf-8"), "application/json"
    if export_format == "xlsx":
        from openpyxl import Workbook
        workbook = Workbook(write_only=True)
        sheet = workbook.create_sheet("Unternehmen")
        fields = list(rows[0])
        sheet.append(fields)
        for row in rows:
            sheet.append([safe_cell(row.get(field)) for field in fields])
        data = io.BytesIO()
        workbook.save(data)
        return data.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    raise ValueError("Unbekanntes Exportformat")
