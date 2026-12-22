"""Provider-independent AI gateway with modern defaults, fallback model failover, tool loops, and live SSE streaming."""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limiter import get_rate_limiter
from app.models.ai_lifeos import AIUsageLog

logger = logging.getLogger(__name__)

_DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "anthropic": "https://api.anthropic.com",
    "ollama": "http://127.0.0.1:11434/v1",
}

_DEFAULT_MODELS = {
    "openai": "gpt-4.1-mini",
    "openrouter": "openai/gpt-4.1-mini",
    "gemini": "gemini-2.5-flash",
    "anthropic": "claude-sonnet-4-20250514",
    "ollama": "llama3.1",
}

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


@dataclass
class AIToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class AIResponse:
    ok: bool
    mode: str  # "hybrid_llm" | "deterministic"
    text: str = ""
    tool_calls: list[AIToolCall] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0
    latency_ms: int = 0
    model_used: str = ""
    error: str | None = None


class AIProviderService:
    """Centralized LLM gateway supporting OpenAI-compatible and Anthropic APIs."""

    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    @property
    def provider(self) -> str:
        raw = (self.settings.ai_provider or "").strip().lower()
        if not raw and self.settings.ai_base_url:
            return "custom"
        return raw or "unconfigured"

    @property
    def model(self) -> str:
        if self.settings.ai_model and self.settings.ai_model.strip():
            return self.settings.ai_model.strip()
        return _DEFAULT_MODELS.get(self.provider, "deterministic-engine")

    @property
    def fallback_model(self) -> str | None:
        fb = (self.settings.ai_fallback_model or "").strip()
        if fb and fb != self.model:
            return fb
        return None

    @property
    def base_url(self) -> str:
        if self.settings.ai_base_url and self.settings.ai_base_url.strip():
            return self.settings.ai_base_url.strip().rstrip("/")
        return _DEFAULT_BASE_URLS.get(self.provider, "")

    @property
    def is_configured(self) -> bool:
        return self.settings.ai_configured

    def status_dict(self) -> dict[str, Any]:
        return {
            "ai_configured": self.is_configured,
            "provider": self.provider,
            "model": self.model if self.is_configured else "deterministic-constraint-engine",
            "fallback_model": self.fallback_model if self.is_configured else None,
            "mode": "hybrid_llm" if self.is_configured else "deterministic",
            "routing_configured": self.settings.routing_configured,
        }

    def check_rate_limit(self, user_id: UUID) -> None:
        if self.settings.rate_limit_enabled:
            get_rate_limiter().check(
                f"ai:{user_id}",
                limit=self.settings.ai_rate_limit_per_minute,
                window_seconds=60,
            )

    def _estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        in_cost = (prompt_tokens / 1_000_000.0) * self.settings.ai_cost_input_per_1m
        out_cost = (completion_tokens / 1_000_000.0) * self.settings.ai_cost_output_per_1m
        return round(in_cost + out_cost, 6)

    def _record_usage(
        self,
        *,
        user_id: UUID,
        feature: str,
        model_name: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        latency_ms: int = 0,
        status: str = "ok",
    ) -> float:
        cost = self._estimate_cost(prompt_tokens, completion_tokens)
        chosen = model_name or self.model
        log = AIUsageLog(
            user_id=user_id,
            feature=feature[:32],
            provider=self.provider[:32],
            model=(chosen if status == "ok" else "deterministic-constraint-engine")[:120],
            prompt_tokens=max(0, prompt_tokens),
            completion_tokens=max(0, completion_tokens),
            estimated_cost_usd=cost,
            latency_ms=max(0, latency_ms),
            status=status,
        )
        self.db.add(log)
        self.db.flush()
        return cost

    def complete(
        self,
        *,
        user_id: UUID,
        feature: str,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        json_mode: bool = False,
        temperature: float = 0.3,
        max_tokens: int = 1200,
    ) -> AIResponse:
        """Invoke primary LLM (with retries + optional fallback model), or signal deterministic fallback."""
        if not self.is_configured:
            self._record_usage(user_id=user_id, feature=feature, status="fallback")
            return AIResponse(ok=False, mode="deterministic", error="AI provider is not configured.")

        if not self.base_url:
            self._record_usage(user_id=user_id, feature=feature, status="fallback")
            return AIResponse(ok=False, mode="deterministic", error="AI base URL is missing.")

        models_to_try = [self.model]
        if self.fallback_model:
            models_to_try.append(self.fallback_model)

        t0 = time.monotonic()
        attempts = max(1, self.settings.ai_max_retries + 1)
        last_err: str | None = None

        for model_name in models_to_try:
            retry_json_mode = json_mode
            for attempt in range(attempts):
                try:
                    if self.provider == "anthropic":
                        resp = self._call_anthropic(
                            model_name=model_name,
                            system_prompt=system_prompt,
                            messages=messages,
                            tools=tools,
                            temperature=temperature,
                            max_tokens=max_tokens,
                        )
                    else:
                        resp = self._call_openai_compat(
                            model_name=model_name,
                            system_prompt=system_prompt,
                            messages=messages,
                            tools=tools,
                            json_mode=retry_json_mode,
                            temperature=temperature,
                            max_tokens=max_tokens,
                        )
                    latency_ms = int((time.monotonic() - t0) * 1000)
                    cost = self._record_usage(
                        user_id=user_id,
                        feature=feature,
                        model_name=model_name,
                        prompt_tokens=resp.prompt_tokens,
                        completion_tokens=resp.completion_tokens,
                        latency_ms=latency_ms,
                        status="ok",
                    )
                    resp.latency_ms = latency_ms
                    resp.estimated_cost_usd = cost
                    resp.model_used = model_name
                    return resp
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_err = f"network_error:{type(exc).__name__}"
                except httpx.HTTPStatusError as exc:
                    code = exc.response.status_code
                    last_err = f"http_{code}"
                    # Gracefully retry once without response_format if the provider rejects json_object mode
                    if code == 400 and retry_json_mode and self.provider != "anthropic":
                        retry_json_mode = False
                        continue
                    if code not in (429, 500, 502, 503, 504):
                        break
                except Exception as exc:
                    last_err = f"unexpected:{type(exc).__name__}"
                    break
                if attempt < attempts - 1:
                    time.sleep(0.35 * (2**attempt))

        latency_ms = int((time.monotonic() - t0) * 1000)
        logger.warning(
            "AI provider call fell back to deterministic mode",
            extra={"extra_data": {"provider": self.provider, "feature": feature, "error": last_err}},
        )
        self._record_usage(user_id=user_id, feature=feature, latency_ms=latency_ms, status="error")
        return AIResponse(ok=False, mode="deterministic", latency_ms=latency_ms, error=last_err)

    def stream_text(
        self,
        *,
        user_id: UUID,
        feature: str,
        system_prompt: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.35,
        max_tokens: int = 1600,
    ) -> Iterator[str]:
        """Yield live text deltas from OpenAI-compatible or Anthropic streaming endpoints."""
        if not self.is_configured or not self.base_url:
            return

        t0 = time.monotonic()
        emitted = 0
        status = "ok"
        try:
            if self.provider == "anthropic":
                headers = {
                    "Content-Type": "application/json",
                    "x-api-key": self.settings.ai_api_key or "",
                    "anthropic-version": "2023-06-01",
                }
                payload = {
                    "model": self.model,
                    "system": system_prompt,
                    "messages": [
                        {"role": m["role"] if m["role"] in ("user", "assistant") else "user", "content": m["content"]}
                        for m in messages
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                }
                with (
                    httpx.Client(timeout=self.settings.ai_timeout_seconds) as client,
                    client.stream("POST", f"{self.base_url}/v1/messages", headers=headers, json=payload) as res,
                ):
                    res.raise_for_status()
                    for line in res.iter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == "[DONE]":
                            continue
                        evt = json.loads(raw)
                        if evt.get("type") == "content_block_delta":
                            delta = str((evt.get("delta") or {}).get("text") or "")
                            if delta:
                                emitted += len(delta)
                                yield delta
            else:
                headers = {"Content-Type": "application/json"}
                if self.settings.ai_api_key:
                    headers["Authorization"] = f"Bearer {self.settings.ai_api_key}"
                payload = {
                    "model": self.model,
                    "messages": [{"role": "system", "content": system_prompt}, *messages],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                }
                with (
                    httpx.Client(timeout=self.settings.ai_timeout_seconds) as client,
                    client.stream("POST", f"{self.base_url}/chat/completions", headers=headers, json=payload) as res,
                ):
                    res.raise_for_status()
                    for line in res.iter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == "[DONE]":
                            continue
                        evt = json.loads(raw)
                        choice = (evt.get("choices") or [{}])[0]
                        delta = str(((choice.get("delta") or {}).get("content")) or "")
                        if delta:
                            emitted += len(delta)
                            yield delta
        except Exception as exc:
            status = "error"
            logger.warning("AI streaming interrupted", extra={"extra_data": {"error": type(exc).__name__}})
        finally:
            latency_ms = int((time.monotonic() - t0) * 1000)
            self._record_usage(
                user_id=user_id,
                feature=feature,
                model_name=self.model,
                completion_tokens=max(0, emitted // 4),
                latency_ms=latency_ms,
                status=status if emitted > 0 else "error",
            )

    def _call_openai_compat(
        self,
        *,
        model_name: str,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        json_mode: bool,
        temperature: float,
        max_tokens: int,
    ) -> AIResponse:
        headers = {"Content-Type": "application/json"}
        if self.settings.ai_api_key:
            headers["Authorization"] = f"Bearer {self.settings.ai_api_key}"

        payload: dict[str, Any] = {
            "model": model_name,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t["name"],
                        "description": t["description"],
                        "parameters": t["parameters"],
                    },
                }
                for t in tools
            ]
            payload["tool_choice"] = "auto"

        with httpx.Client(timeout=self.settings.ai_timeout_seconds) as client:
            res = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
            res.raise_for_status()
            data = res.json()

        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        text = str(msg.get("content") or "").strip()
        tool_calls: list[AIToolCall] = []
        for idx, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except Exception:
                parsed_args = {}
            if fn.get("name"):
                tool_calls.append(
                    AIToolCall(
                        id=str(tc.get("id") or f"tc_{idx}"),
                        name=str(fn["name"]),
                        arguments=parsed_args if isinstance(parsed_args, dict) else {},
                    )
                )

        usage = data.get("usage") or {}
        return AIResponse(
            ok=True,
            mode="hybrid_llm",
            text=text,
            tool_calls=tool_calls,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
        )

    def _call_anthropic(
        self,
        *,
        model_name: str,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None,
        temperature: float,
        max_tokens: int,
    ) -> AIResponse:
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.settings.ai_api_key or "",
            "anthropic-version": "2023-06-01",
        }
        payload: dict[str, Any] = {
            "model": model_name,
            "system": system_prompt,
            "messages": [
                {
                    "role": m["role"] if m["role"] in ("user", "assistant") else "user",
                    "content": m["content"],
                }
                for m in messages
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "input_schema": t["parameters"],
                }
                for t in tools
            ]

        with httpx.Client(timeout=self.settings.ai_timeout_seconds) as client:
            res = client.post(f"{self.base_url}/v1/messages", headers=headers, json=payload)
            res.raise_for_status()
            data = res.json()

        texts: list[str] = []
        tool_calls: list[AIToolCall] = []
        for idx, block in enumerate(data.get("content") or []):
            if block.get("type") == "text":
                texts.append(str(block.get("text") or ""))
            elif block.get("type") == "tool_use" and block.get("name"):
                raw_in = block.get("input") or {}
                tool_calls.append(
                    AIToolCall(
                        id=str(block.get("id") or f"tc_{idx}"),
                        name=str(block["name"]),
                        arguments=raw_in if isinstance(raw_in, dict) else {},
                    )
                )

        usage = data.get("usage") or {}
        return AIResponse(
            ok=True,
            mode="hybrid_llm",
            text="\n".join(texts).strip(),
            tool_calls=tool_calls,
            prompt_tokens=int(usage.get("input_tokens") or 0),
            completion_tokens=int(usage.get("output_tokens") or 0),
        )

    @staticmethod
    def parse_json_object(raw_text: str) -> dict[str, Any] | None:
        """Safely extract and parse a JSON object from raw LLM text."""
        if not raw_text:
            return None
        candidates = [raw_text.strip()]
        match = _JSON_BLOCK_RE.search(raw_text)
        if match:
            candidates.insert(0, match.group(1).strip())
        for c in candidates:
            try:
                parsed = json.loads(c)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
        start = raw_text.find("{")
        end = raw_text.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(raw_text[start : end + 1])
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return None
        return None
