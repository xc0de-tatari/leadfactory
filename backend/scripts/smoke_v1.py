#!/usr/bin/env python3
"""Kurzer API-Smoke-Test für v1.0 — lokal: python scripts/smoke_v1.py"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from typing import Any, Optional, Tuple, Union

BASE = "http://127.0.0.1:8000"
TENANT = "demo"


def req(
    method: str, path: str, body: Optional[dict] = None
) -> Tuple[int, float, Union[dict, list, str]]:
    url = f"{BASE}{path}"
    headers = {"X-Tenant-Slug": TENANT}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=30) as resp:
            elapsed = time.perf_counter() - t0
            raw = resp.read().decode()
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw[:200]
            return resp.status, elapsed, parsed
    except Exception as e:
        return 0, time.perf_counter() - t0, str(e)


def main() -> int:
    checks = [
        ("GET", "/api/health", None),
        ("GET", "/api/leads/stats", None),
        ("GET", "/api/leads?page=1&page_size=10", None),
        ("GET", "/api/lead-groups", None),
        ("GET", "/api/jobs", None),
        ("GET", "/api/sales/stats", None),
        ("GET", "/api/sales/pipeline", None),
        ("GET", "/api/email/campaigns", None),
        ("GET", "/api/settings", None),
        ("POST", "/api/leads/export/prepare", {"max_leads": 3}),
        ("GET", "/api/audit/logs?limit=5", None),
        ("GET", "/api/auth/config", None),
        ("GET", "/api/team/members", None),
    ]
    failed = 0
    print(f"Smoke v1.0 → {BASE} (tenant={TENANT})\n")
    for method, path, body in checks:
        status, elapsed, payload = req(method, path, body)
        ok = 200 <= status < 300
        if not ok:
            failed += 1
        mark = "OK" if ok else "FAIL"
        print(f"[{mark}] {status} {elapsed*1000:.0f}ms {method} {path}")
        if not ok:
            print(f"       {payload}")
    print(f"\n{'All passed' if failed == 0 else f'{failed} failed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
