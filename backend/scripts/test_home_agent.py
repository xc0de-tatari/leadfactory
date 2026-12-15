#!/usr/bin/env python3
"""Home-Agent: Flow-Parität, Kalender-Parsing, Scheduler."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://127.0.0.1:8000"
TENANT = "demo"


def http(method: str, path: str, body: dict | None = None, timeout: int = 30):
    url = f"{BASE}{path}"
    headers = {"X-Tenant-Slug": TENANT}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            return resp.status, time.perf_counter() - t0, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            payload = json.loads(raw)
        except Exception:
            payload = raw[:300]
        return e.code, time.perf_counter() - t0, payload
    except Exception as e:
        return 0, time.perf_counter() - t0, str(e)


def test_schedule_parse():
    from app.services.schedule_parse import parse_scheduled_at, format_scheduled_de

    print("\n--- schedule_parse ---")
    iso = "2026-08-15T14:30"
    dt = parse_scheduled_at(iso)
    assert dt is not None, "ISO parse failed"
    print(f"  [OK] {iso} → UTC {dt.isoformat()} → DE {format_scheduled_de(dt)}")
    de = parse_scheduled_at("20.08.2026 10:00")
    assert de is not None
    print(f"  [OK] DE format → {format_scheduled_de(de)}")
    return True


def test_task_registry_parity():
    from app.services.home_agent.task_registry import TASKS

    print("\n--- Task-Registry (Pflicht-Schritte) ---")
    ok = True
    checks = {
        "campaign_setup": ["start_mode", "scheduled_at", "step_count", "snippet_pack", "confirm"],
        "discovery_google": ["start_mode", "scheduled_at", "query", "location", "max_results"],
        "lead_group_city": ["city", "group_name"],
    }
    for tid, required_ids in checks.items():
        step_ids = [s.id for s in TASKS[tid].steps]
        for rid in required_ids:
            if rid not in step_ids:
                print(f"  [FAIL] {tid} fehlt Schritt {rid}")
                ok = False
        if ok:
            print(f"  [OK] {tid} ({len(step_ids)} Schritte)")
    return ok


async def test_runner_skips():
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.models.tenant import Tenant
    from app.services.home_agent.runner import _should_skip_step
    from app.services.home_agent.session_store import AgentSession
    from app.services.home_agent.task_registry import get_task
    from sqlalchemy import select

    print("\n--- Runner skip (Geplant vs Sofort) ---")
    async with AsyncSessionLocal() as db:
        t = (await db.execute(select(Tenant).where(Tenant.slug == settings.default_tenant_slug))).scalar_one()
        task = get_task("campaign_setup")
        s = AgentSession(
            id="x", tenant_id=t.id, task_id="campaign_setup", step_index=0,
            slots={"start_mode": "Sofort starten (nach Anlegen)"},
        )
        step = next(x for x in task.steps if x.id == "scheduled_at")
        assert _should_skip_step(s, step) is True
        s.slots["start_mode"] = "Geplant — Datum & Uhrzeit (nächste Schritte)"
        assert _should_skip_step(s, step) is False
        print("  [OK] scheduled_at skip bei Sofort")
    return True


async def test_campaign_schedule_dry():
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.models.tenant import Tenant
    from app.services.schedule_parse import parse_scheduled_at
    from sqlalchemy import select

    print("\n--- Kampagne planen (Parse + Zukunft) ---")
    when = parse_scheduled_at("2030-01-15T09:00")
    assert when and when > datetime.utcnow()
    print(f"  [OK] Zukunft {when.isoformat()}")
    return True


async def test_all_executors_smoke():
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.models.tenant import Tenant
    from app.services.home_agent.executor import execute_task
    from app.services.home_agent.task_registry import TASKS
    from sqlalchemy import select

    print("\n--- Executor smoke (alle Tasks) ---")
    async with AsyncSessionLocal() as db:
        t = (await db.execute(select(Tenant).where(Tenant.slug == settings.default_tenant_slug))).scalar_one()
        tid = t.id
        for task_id in TASKS:
            task = TASKS[task_id]
            slots: dict = {}
            if task_id == "discovery_google":
                slots = {
                    "query": "Test",
                    "location": "Kelsterbach",
                    "max_results": "100",
                    "start_mode": "Geplant — Datum & Uhrzeit",
                    "scheduled_at": "2030-06-01T08:00",
                }
            elif task_id == "lead_group_city":
                slots = {"city": "Kelsterbach", "group_name": "Test Joystick"}
            elif task_id == "campaign_setup":
                continue  # würde echte Kampagne anlegen
            res = await execute_task(db, tid, task, slots)
            assert res.get("message"), f"{task_id} keine message"
            print(f"  [OK] {task_id}: {str(res.get('message',''))[:70]}…")
    return True


async def test_agent_flow_internal():
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.models.tenant import Tenant
    from app.services.home_agent.runner import advance_session, build_session_response
    from app.services.home_agent.session_store import create_session
    from sqlalchemy import select

    print("\n--- Agent-Flow (Pulse) ---")
    async with AsyncSessionLocal() as db:
        t = (await db.execute(select(Tenant).where(Tenant.slug == settings.default_tenant_slug))).scalar_one()
        s = create_session(t.id, "pulse_insights")
        await build_session_response(db, s)
        await advance_session(db, s, confirmed=True)
        r = await build_session_response(db, s)
        done = r.status == "completed"
        print(f"  [{'OK' if done else 'FAIL'}] pulse status={r.status}")
        return done


async def test_openai_direct():
    from app.core.config import settings
    from app.services.home_agent.openai_helper import openai_model_chain, polish_with_openai

    print("\n--- OpenAI (direkt) ---")
    if not settings.openai_api_key:
        print("  SKIP (kein Key)")
        return True
    print(f"  Kette: {openai_model_chain()}")
    _, used, _ = await polish_with_openai("kurzer test text", kind="email")
    print(f"  [{'OK' if used else 'WARN'}] polish used_openai={used}")
    return True


def test_http_home():
    print("\n--- HTTP /api/home ---")
    ok = True
    for method, path, body, label in [
        ("GET", "/api/home/tasks", None, "tasks"),
        ("GET", "/api/home/context", None, "context"),
    ]:
        status, elapsed, payload = http(method, path, body)
        good = 200 <= status < 300
        ok = ok and good
        print(f"  [{'OK' if good else 'FAIL'}] {label} {status} {elapsed*1000:.0f}ms")
        if not good:
            print(f"        {payload}")
    return ok


async def run_all_async():
    reg_ok = test_task_registry_parity()
    parse_ok = test_schedule_parse()
    skip_ok = await test_runner_skips()
    sched_ok = await test_campaign_schedule_dry()
    exec_ok = await test_all_executors_smoke()
    flow_ok = await test_agent_flow_internal()
    oai_ok = await test_openai_direct()
    return reg_ok and parse_ok and skip_ok and sched_ok and exec_ok and flow_ok and oai_ok


def main():
    print(f"Home-Agent Tests → tenant={TENANT}")
    test_http_home()
    async_ok = asyncio.run(run_all_async())
    print(f"\n{'✅ Alle Kern-Checks OK' if async_ok else '⚠️ Fehler oben prüfen'}")
    return 0 if async_ok else 1


if __name__ == "__main__":
    sys.exit(main())
