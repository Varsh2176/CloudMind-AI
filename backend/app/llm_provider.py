"""
Modular LLM Provider for natural-language constraint extraction & explainability.

Supports:
- Grok (xAI OpenAI-compatible API)
- OpenAI / OpenAI-compatible endpoints
- Transparent Demo Mode (deterministic rule-based extractor) when API keys are absent.
"""
import json
import logging
import re
from datetime import datetime
from typing import Any, Optional
import httpx
from pydantic import ValidationError
from app.config import get_settings, mask_secret
from app.models import ExtractedConstraint

logger = logging.getLogger("cloudmind.llm")

MONTH_MAP = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}


def _extract_date_from_text(text: str, reference_year: int = 2026) -> Optional[str]:
    """Parse explicit ISO dates or natural-language dates like 'January 5' or 'Jan 5, 2027'."""
    iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if iso_match:
        return iso_match.group(1)

    # e.g., "until January 5, 2027" or "until Jan 5"
    month_pattern = "|".join(MONTH_MAP.keys())
    m = re.search(
        rf"\b({month_pattern})\s+(\d{{1,2}})(?:,?\s*(\d{{4}}))?\b",
        text,
        flags=re.IGNORECASE,
    )
    if m:
        month_num = MONTH_MAP[m.group(1).lower()]
        day_num = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else (reference_year + 1 if month_num <= 2 else reference_year)
        try:
            dt = datetime(year, month_num, day_num)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None
    return None


def _rule_based_extract(
    explanation: str,
    resource_name: str,
    team: str,
    decision: str,
    expires_at_override: Optional[str] = None,
) -> ExtractedConstraint:
    """Transparent local fallback extractor used strictly in Demo Mode."""
    lower = explanation.lower().strip()
    expires_at = expires_at_override or _extract_date_from_text(explanation)

    # Determine constraint type & default validity/scope
    constraint_type = "custom"
    validity = "recurring"
    scope = "resource"
    confidence = 0.80
    workload_pattern = None
    reason = explanation.strip()[:280] or f"Engineer chose to {decision} recommendation."

    if any(k in lower for k in ["freeze", "code freeze", "change freeze", "deployment freeze", "holiday"]):
        constraint_type = "deployment_freeze"
        validity = "temporary"
        confidence = 0.92
        workload_pattern = "deployment freeze"
        if any(k in lower for k in ["all ", "team", "entire", "infrastructure"]):
            scope = "global" if "all infrastructure" in lower or "all changes" in lower else "team"
        if not expires_at:
            expires_at = "2027-01-05"
    elif any(k in lower for k in ["month-end", "month end", "quarter-end", "settlement", "payroll", "batch", "scheduled", "cron", "close"]):
        constraint_type = "scheduled_workload"
        validity = "recurring"
        confidence = 0.88
        workload_pattern = "month-end settlement" if "settlement" in lower else "scheduled batch workload"
        if "settlement" in lower:
            reason = "Month-end settlement processing"
    elif any(k in lower for k in ["audit", "soc2", "pci", "hipaa", "gdpr", "compliance", "regulator"]):
        constraint_type = "security_audit" if "audit" in lower else "compliance_hold"
        validity = "temporary" if expires_at else "recurring"
        confidence = 0.90
        workload_pattern = "security audit"
    elif any(k in lower for k in ["outage", "incident", "rollback", "latency", "crashed", "sev1", "sev-1", "failed"]):
        constraint_type = "previous_outage"
        validity = "recurring"
        confidence = 0.87
        workload_pattern = "previous incident"
    elif any(k in lower for k in ["critical", "revenue", "tier-1", "tier 1", "checkout", "sla", "customer-facing", "never downsize"]):
        constraint_type = "critical_workload"
        validity = "permanent"
        confidence = 0.86
        workload_pattern = "critical workload"
    elif decision == "postpone" or expires_at:
        constraint_type = "deployment_freeze"
        validity = "temporary"
        confidence = 0.82
        workload_pattern = "temporary hold"

    if any(k in lower for k in ["all ", "every "]) and any(k in lower for k in ["team", "platform", "payments", "analytics", "core"]):
        scope = "team"
    if "all infrastructure" in lower or "company-wide" in lower or "org-wide" in lower:
        scope = "global"

    if decision == "postpone" and not expires_at:
        validity = "temporary"

    return ExtractedConstraint(
        constraint_type=constraint_type,
        resource=resource_name,
        team=team,
        reason=reason,
        validity=validity,
        scope=scope,
        expires_at=expires_at,
        confidence=confidence,
        workload_pattern=workload_pattern,
    )


async def extract_constraint_from_explanation(
    explanation: str,
    resource_name: str,
    team: str,
    decision: str,
    expires_at_override: Optional[str] = None,
) -> tuple[ExtractedConstraint, str]:
    """
    Convert engineer's natural-language explanation into a validated ExtractedConstraint.
    Returns (constraint, llm_mode_used).
    """
    settings = get_settings()
    mode = settings.effective_llm_mode

    if mode == "demo" or not explanation.strip():
        if mode == "demo" and settings.llm_fallback_reason:
            logger.warning("%s", settings.llm_fallback_reason)
        extracted = _rule_based_extract(
            explanation=explanation,
            resource_name=resource_name,
            team=team,
            decision=decision,
            expires_at_override=expires_at_override,
        )
        return extracted, "demo"

    system_prompt = (
        "You are a FinOps operational constraint extractor. "
        "Return ONLY valid JSON matching this schema:\n"
        "{\n"
        '  "constraint_type": "scheduled_workload" | "deployment_freeze" | "security_audit" | "critical_workload" | "previous_outage" | "compliance_hold" | "custom",\n'
        '  "resource": "<resource name>",\n'
        '  "team": "<team name>",\n'
        '  "reason": "<concise structured reason>",\n'
        '  "validity": "recurring" | "temporary" | "permanent",\n'
        '  "scope": "resource" | "team" | "global",\n'
        '  "expires_at": "YYYY-MM-DD" or null,\n'
        '  "confidence": 0.0 to 1.0,\n'
        '  "workload_pattern": "<short pattern label>" or null\n'
        "}\n"
        "Never include markdown fences or extra commentary."
    )
    user_prompt = (
        f"Resource: {resource_name}\n"
        f"Team: {team}\n"
        f"Engineer decision: {decision}\n"
        f"Current date: 2026-12-18\n"
        f"Explanation: {explanation}\n"
        f"Explicit expiry override: {expires_at_override or 'none'}"
    )

    endpoint = settings.llm_base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            raw_content = data["choices"][0]["message"]["content"].strip()
            raw_content = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_content, flags=re.IGNORECASE).strip()
            parsed = json.loads(raw_content)
            if expires_at_override:
                parsed["expires_at"] = expires_at_override
            parsed.setdefault("resource", resource_name)
            parsed.setdefault("team", team)
            validated = ExtractedConstraint.model_validate(parsed)
            return validated, mode
    except (httpx.HTTPError, KeyError, json.JSONDecodeError, ValidationError) as exc:
        logger.warning(
            "External LLM call failed (provider=%s, model=%s, key=%s, error=%s); falling back to demo extractor.",
            mode,
            settings.llm_model,
            mask_secret(settings.llm_api_key),
            type(exc).__name__,
        )
        # Safe fallback to validated local extraction if external LLM call or JSON validation fails
        fallback = _rule_based_extract(
            explanation=explanation,
            resource_name=resource_name,
            team=team,
            decision=decision,
            expires_at_override=expires_at_override,
        )
        return fallback, "demo_fallback"
