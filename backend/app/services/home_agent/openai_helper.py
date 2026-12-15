"""OpenAI — optional für E-Mail-Verfeinerung im Home-Agent (GPT-5 → GPT-4 Fallback)."""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple

import httpx

from app.core.config import settings

log = logging.getLogger("leadfactory.home_agent")

_RETRYABLE_STATUS = {404, 429, 500, 502, 503}


def openai_model_chain() -> List[str]:
    """Reihenfolge: Primary (GPT-5), dann Fallback (GPT-4)."""
    chain: List[str] = []
    for raw in (settings.openai_model, settings.openai_model_fallback):
        m = (raw or "").strip()
        if m and m not in chain:
            chain.append(m)
    if not chain:
        chain.append("gpt-5-mini")
        chain.append("gpt-4o-mini")
    return chain


def _completion_body(model: str, system: str, user: str) -> dict:
    """GPT-5 nutzt max_completion_tokens; GPT-4 max_tokens."""
    body: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if model.startswith("gpt-5") or model.startswith("o3") or model.startswith("o4"):
        body["max_completion_tokens"] = 1200
    else:
        body["temperature"] = 0.4
        body["max_tokens"] = 1200
    return body


async def _chat_completion(
    client: httpx.AsyncClient,
    *,
    model: str,
    system: str,
    user: str,
) -> str:
    r = await client.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        },
        json=_completion_body(model, system, user),
    )
    if r.status_code != 200:
        body = r.text[:300]
        log.warning("OpenAI model=%s status=%s body=%s", model, r.status_code, body)
        raise RuntimeError(f"OpenAI {r.status_code}: {body}")
    data = r.json()
    return data["choices"][0]["message"]["content"].strip()


async def polish_with_openai(
    text: str,
    *,
    kind: str = "email",
    context: Optional[str] = None,
) -> Tuple[str, bool, str]:
    """Returns (polished_text, used_openai, model_used)."""
    raw = (text or "").strip()
    if not raw:
        return raw, False, ""

    if not settings.openai_api_key:
        from app.services.comment_ai_service import polish_sales_comment

        return polish_sales_comment(raw, context=context), False, "rules"

    system = (
        "Du bist ein B2B-Outreach-Assistent für LeadFactory DE. "
        "Formuliere professionell, klar, auf Deutsch, ohne übertriebene Floskeln. "
        "Gib nur den fertigen Text zurück, keine Erklärung."
    )
    if kind == "email":
        user = f"Verfeinere diese Outreach-E-Mail (Plain-Text):\n\n{raw}"
    else:
        user = f"Verbessere diesen Text:\n\n{raw}"
    if context:
        user += f"\n\nKontext: {context}"

    last_err: Optional[Exception] = None
    async with httpx.AsyncClient(timeout=60.0) as client:
        for model in openai_model_chain():
            try:
                out = await _chat_completion(client, model=model, system=system, user=user)
                if model != openai_model_chain()[0]:
                    log.info("OpenAI polish succeeded with fallback model %s", model)
                return out, True, model
            except Exception as e:
                last_err = e
                log.warning("OpenAI polish failed for %s: %s", model, e)
                continue

    log.exception("OpenAI polish exhausted model chain: %s", last_err)
    from app.services.comment_ai_service import polish_sales_comment

    return polish_sales_comment(raw, context=context), False, "rules"
