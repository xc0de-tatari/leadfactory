#!/usr/bin/env python3
"""Smoke-Test: Excel-Import mit vielen Zeilen (Preview + async Job über HTTP)."""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from io import BytesIO
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import httpx
except ImportError:
    print("httpx fehlt — pip install httpx")
    sys.exit(1)

BASE = os.environ.get("IMPORT_TEST_BASE", "http://127.0.0.1:8000").rstrip("/")
TENANT = os.environ.get("IMPORT_TEST_TENANT", "demo")
ROWS = int(os.environ.get("IMPORT_TEST_ROWS", "12000"))
POLL_SEC = float(os.environ.get("IMPORT_TEST_POLL_SEC", "2"))


def xlsx_bytes(n: int) -> bytes:
    df = pd.DataFrame({
        "Unternehmensname": [f"Import Test {i} GmbH" for i in range(n)],
        "E-Mail": [f"import{i}@smoke-test.example" for i in range(n)],
        "Telefon": [f"+49 30 {i:07d}" for i in range(n)],
        "Stadt": ["Berlin"] * n,
        "PLZ": ["10115"] * n,
    })
    buf = BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


def poll_job(client: httpx.Client, job_id: int, headers: dict) -> dict:
    deadline = time.time() + 900
    while time.time() < deadline:
        r = client.get(f"{BASE}/api/jobs/{job_id}", headers=headers)
        r.raise_for_status()
        job = r.json()
        status = job.get("status")
        progress = job.get("progress", 0)
        total = job.get("total", 0)
        print(f"  … Job #{job_id}: {status} {progress}/{total}")
        if status == "completed":
            return job
        if status in ("failed", "cancelled"):
            print("  FEHLER:", job.get("error_message", status))
            sys.exit(1)
        time.sleep(POLL_SEC)
    print("  FEHLER: Timeout beim Job-Polling")
    sys.exit(1)


def main() -> int:
    raw = xlsx_bytes(ROWS)
    name = f"smoke-{ROWS}-{uuid.uuid4().hex[:8]}.xlsx"
    headers = {"X-Tenant-Slug": TENANT}

    print(f"▶ Health {BASE}/api/health …")
    with httpx.Client(timeout=30.0) as client:
        r = client.get(f"{BASE}/api/health")
        r.raise_for_status()
        print("  OK", r.json().get("database"))

        print(f"▶ Preview {ROWS:,} Zeilen ({len(raw) / 1024 / 1024:.1f} MB) …")
        t0 = time.perf_counter()
        r = client.post(
            f"{BASE}/api/leads/import/preview",
            headers=headers,
            files={"file": (name, raw, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            timeout=180.0,
        )
        preview_ms = (time.perf_counter() - t0) * 1000
        if r.status_code != 200:
            print("  FEHLER Preview:", r.status_code, r.text[:500])
            return 1
        preview = r.json()
        print(f"  OK {preview['row_count']:,} Zeilen in {preview_ms:.0f} ms")

        mapping = {k: v for k, v in preview["suggested_mapping"].items() if v}
        staging_token = preview.get("staging_token")
        if not staging_token:
            print("  FEHLER Preview: staging_token fehlt")
            return 1
        payload = {
            "staging_token": staging_token,
            "filename": preview["filename"],
            "column_mapping": mapping,
            "status": "new",
            "industry": "Smoke-Test",
            "destination": "all",
            "row_count": preview["row_count"],
        }

        print(f"▶ Start async Import (POST /import/start, staging_token) …")
        t0 = time.perf_counter()
        r = client.post(
            f"{BASE}/api/leads/import/start",
            headers=headers,
            data={"payload": json.dumps(payload)},
            timeout=60.0,
        )
        if r.status_code != 202:
            print("  FEHLER Start:", r.status_code, r.text[:500])
            return 1
        started = r.json()
        job_id = started["job_id"]
        print(f"  OK Job #{job_id} ({started['row_count']:,} Zeilen)")

        job = poll_job(client, job_id, headers)
        exec_ms = (time.perf_counter() - t0) * 1000
        cfg = job.get("config") or {}
        result = cfg.get("import_result") or cfg
        imported = result.get("imported", job.get("results_count"))
        print(
            f"  OK imported={imported:,} "
            f"skipped={result.get('skipped', 0)} dup={result.get('duplicates_skipped', 0)} "
            f"in {exec_ms:.0f} ms"
        )
        if imported != ROWS:
            print("  FEHLER: erwartete", ROWS, "importiert")
            return 1

    print("✅ Import-Smoke-Test bestanden")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
