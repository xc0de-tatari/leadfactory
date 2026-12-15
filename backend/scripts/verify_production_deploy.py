#!/usr/bin/env python3
"""Prüft ob Production den erwarteten Lead-Listen-Fix ausliefert."""
from __future__ import annotations

import json
import os
import sys
import time

import httpx

BASE = os.environ.get("VERIFY_BASE", "https://lead-factory.onrender.com").rstrip("/")
MIN_VERSION = "1.2.1"
EXPECTED_COMMIT_PREFIX = os.environ.get("VERIFY_COMMIT", "")[:12]


def main() -> int:
    with httpx.Client(timeout=30) as client:
        r = client.get(f"{BASE}/api/health")
        r.raise_for_status()
        health = r.json()
    print(json.dumps(health, indent=2))
    version = health.get("version", "")
    commit = (health.get("git_commit") or "unknown")[:12]
    if version < MIN_VERSION:
        print(f"\n❌ Production läuft noch auf {version} — Render Deploy fehlt (erwartet >={MIN_VERSION}).")
        print("   Render Dashboard → lead-factory-api → Manual Deploy → Deploy latest commit")
        return 1
    if EXPECTED_COMMIT_PREFIX and not commit.startswith(EXPECTED_COMMIT_PREFIX):
        print(f"\n⚠️  git_commit={commit} — erwartet Prefix {EXPECTED_COMMIT_PREFIX}")
    print(f"\n✅ Production Version {version} (commit {commit})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
