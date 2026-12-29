"""Optional pluggable LLM client (Gemini / OpenAI / Ollama) operating in Smart Budget Mode."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)

DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "ollama": "llama3.2:3b",
}


@dataclass
class ActiveLlmConfig:
    provider: str  # gemini | openai | ollama
    model_name: str
    api_key: str = ""
    base_url: str = ""


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.S)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


async def _call_llm(cfg: ActiveLlmConfig, system_prompt: str, user_prompt: str, timeout: float = 45.0) -> str:
    provider = cfg.provider.lower().strip()
    model = cfg.model_name.strip() or DEFAULT_MODELS.get(provider, "")

    async with httpx.AsyncClient(timeout=timeout) as client:
        if provider == "gemini":
            if not cfg.api_key:
                raise ValueError("Gemini API key is required.")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = await client.post(
                url,
                params={"key": cfg.api_key},
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return ""
            parts = candidates[0].get("content", {}).get("parts", [])
            return "".join(p.get("text", "") for p in parts)

        if provider == "openai":
            if not cfg.api_key:
                raise ValueError("OpenAI API key is required.")
            base = (cfg.base_url or "https://api.openai.com/v1").rstrip("/")
            resp = await client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {cfg.api_key}"},
                json={
                    "model": model,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

        if provider == "ollama":
            base = (cfg.base_url or "http://host.docker.internal:11434").rstrip("/")
            resp = await client.post(
                f"{base}/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "format": "json",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("message", {}).get("content", "")

        raise ValueError(f"Unsupported LLM provider: {provider}")


async def test_llm_connection(cfg: ActiveLlmConfig) -> tuple[bool, str]:
    try:
        out = await _call_llm(
            cfg,
            system_prompt='Return strictly valid JSON: {"ok": true}',
            user_prompt="Reply with ok=true.",
            timeout=15.0,
        )
        parsed = _extract_json_block(out)
        if parsed.get("ok") is True or out.strip():
            return True, f"Connected to {cfg.provider} ({cfg.model_name or DEFAULT_MODELS.get(cfg.provider, '')})."
        return False, "Empty response from LLM provider."
    except Exception as exc:
        return False, str(exc)


async def extract_profile_with_llm(raw_text: str, cfg: ActiveLlmConfig) -> dict[str, Any]:
    """Smart Budget Mode #1: Deep structured CV extraction triggered only on PDF upload."""
    system_prompt = (
        "You are an expert international technical and business career analyst. "
        "Extract a structured candidate profile from the resume (which may be in English, Portuguese, or Spanish). "
        "Always output strictly valid JSON with keys: "
        "headline (string), summary (string, 2-3 sentences in English), "
        "domain (one of: engineering, data, product, design, marketing, sales, operations, general), "
        "seniority (one of: intern, junior, mid, senior, staff, lead, manager, executive), "
        "years_experience (number or null), "
        "skills (array of strings, canonical English skill names, max 25), "
        "target_roles (array of 3-5 English job titles), "
        "languages (array of language names in English)."
    )
    user_prompt = f"Resume text:\n{raw_text[:8000]}"
    try:
        raw_out = await _call_llm(cfg, system_prompt, user_prompt)
        return _extract_json_block(raw_out)
    except Exception as exc:
        logger.warning("LLM CV extraction failed (%s); keeping deterministic parse.", exc)
        return {}


async def analyze_job_fit_with_llm(
    profile_summary: dict[str, Any],
    job_data: dict[str, Any],
    score_breakdown: dict[str, Any],
    cfg: ActiveLlmConfig,
    locale: str = "en",
) -> dict[str, Any]:
    """Smart Budget Mode #2: On-demand Deep Fit & Gap Analysis for a single job card."""
    lang_label = "Brazilian Portuguese (PT-BR)" if locale == "pt" else "English"
    system_prompt = (
        f"You are an international remote career coach specializing in helping LATAM professionals land global roles. "
        f"Respond in {lang_label}. Return strictly valid JSON with keys: "
        "summary (string, concise 2-3 sentence honest verdict), "
        "strengths (array of 3-5 specific matching strengths), "
        "gaps (array of 2-4 concrete skill/experience gaps or risks), "
        "pitch_tips (array of 2-3 tailored tips to stand out in the application), "
        "latam_assessment (string, 1-2 sentences evaluating LATAM remote eligibility from the job text)."
    )
    payload = {
        "candidate": profile_summary,
        "job": {
            "title": job_data.get("title"),
            "company": job_data.get("company"),
            "location_raw": job_data.get("location_raw"),
            "latam_tier": job_data.get("latam_tier"),
            "latam_evidence": job_data.get("latam_evidence"),
            "description": (job_data.get("description_text") or "")[:5500],
        },
        "computed_score": score_breakdown,
    }
    raw_out = await _call_llm(cfg, system_prompt, json.dumps(payload, ensure_ascii=False))
    parsed = _extract_json_block(raw_out)
    model_used = f"{cfg.provider}:{cfg.model_name or DEFAULT_MODELS.get(cfg.provider, '')}"
    return {
        "model": model_used,
        "summary": str(parsed.get("summary") or "Analysis completed."),
        "strengths": [str(x) for x in (parsed.get("strengths") or [])][:6],
        "gaps": [str(x) for x in (parsed.get("gaps") or [])][:6],
        "pitch_tips": [str(x) for x in (parsed.get("pitch_tips") or [])][:5],
        "latam_assessment": str(parsed.get("latam_assessment") or ""),
    }
