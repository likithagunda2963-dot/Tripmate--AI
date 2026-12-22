"""Groq LLM integration using LangChain with safe JSON parsing and fallback."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from app.config import get_settings


def _extract_json_object(raw_text: str) -> Optional[dict[str, Any]]:
    """Parse a JSON object cleanly even if wrapped in markdown code fences."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.I)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    return None


class GroqLLMService:
    """Thin wrapper around LangChain's ChatGroq client."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_available(self) -> bool:
        return self.settings.has_groq

    def _build_client(self, temperature: float = 0.35):
        from langchain_groq import ChatGroq

        return ChatGroq(
            api_key=self.settings.groq_api_key,
            model=self.settings.groq_model,
            temperature=temperature,
            max_retries=1,
            timeout=self.settings.request_timeout_seconds,
        )

    def invoke_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.3,
    ) -> tuple[Optional[dict[str, Any]], Optional[str]]:
        """Invoke Groq LLM via LangChain and parse structured JSON response.

        Returns (parsed_dict, error_message). Never exposes secret keys or tracebacks.
        """
        if not self.is_available:
            return None, "Groq API key not configured. Using intelligent Demo Mode."

        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            client = self._build_client(temperature=temperature)
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
            response = client.invoke(messages)
            content = getattr(response, "content", "")
            if isinstance(content, list):
                content = " ".join(str(part) for part in content)
            parsed = _extract_json_object(str(content))
            if not parsed:
                return None, "AI response could not be parsed cleanly. Using verified fallback plan."
            return parsed, None
        except ImportError:
            return None, "LangChain Groq package is not installed. Using Demo Mode."
        except Exception:
            return None, "Groq AI service is temporarily unavailable. Using Demo Mode."
