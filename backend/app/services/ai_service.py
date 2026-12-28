"""Provider-independent AI writing assistant service.

Never fabricates or returns fake AI results when credentials are missing.
"""

from dataclasses import dataclass
from typing import Dict

import httpx
from fastapi import HTTPException, status

from app.core.config import Settings

ACTION_PROMPTS: Dict[str, str] = {
    "ideas": "Generate 5 original, thought-provoking article ideas with brief angles on the given topic.",
    "titles": "Generate 6 compelling, non-clickbait editorial headlines for this article draft.",
    "outline": "Create a structured editorial outline with H2 sections and key takeaways.",
    "grammar": "Improve grammar, clarity, and sentence flow while preserving the author's voice.",
    "rewrite": "Rewrite the selected passage for greater precision, rhythm, and readability.",
    "summarize": "Write a concise 2-3 sentence summary capturing the central argument.",
    "expand": "Expand the selected paragraph with concrete examples and deeper nuance.",
    "tone": "Adjust the tone of the text to match the requested editorial tone.",
    "seo": "Write an SEO meta description under 155 characters that accurately summarizes the piece.",
    "tags": "Suggest 5 concise lowercase hyphenated topic tags as a comma-separated list.",
    "captions": "Write 3 engaging social sharing captions (LinkedIn, X/Twitter, Newsletter teaser).",
}


@dataclass(frozen=True)
class AIResult:
    output: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int


class AIWritingService:
    """Dispatches AI writing tasks to the configured server-side provider."""

    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self.settings = settings
        self.http = http_client

    async def generate(
        self,
        *,
        action_type: str,
        text: str,
        tone: str = "editorial",
        context: str = "",
    ) -> AIResult:
        if not self.settings.is_ai_configured:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "code": "ai_not_configured",
                    "message": (
                        "AI writing assistant is disabled because AI_PROVIDER and AI_API_KEY "
                        "are not configured on the server."
                    ),
                },
            )

        instruction = ACTION_PROMPTS.get(action_type)
        if not instruction:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "invalid_ai_action", "message": f"Unsupported AI action: {action_type}"},
            )

        provider = self.settings.ai_provider.strip().lower()
        model = self.settings.ai_model.strip() or self._default_model(provider)
        system_prompt = (
            "You are Draftly's editorial writing assistant. Respond cleanly in plain text or Markdown "
            f"without preamble. {instruction} Requested tone: {tone}."
        )
        user_prompt = text if not context else f"Context:\n{context}\n\nText:\n{text}"

        if provider in {"openai", "openai_compatible"}:
            return await self._call_openai(model, system_prompt, user_prompt)
        if provider in {"gemini", "google"}:
            return await self._call_gemini(model, system_prompt, user_prompt)
        if provider == "anthropic":
            return await self._call_anthropic(model, system_prompt, user_prompt)

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "unsupported_ai_provider",
                "message": f"Configured AI_PROVIDER '{provider}' is not supported.",
            },
        )

    @staticmethod
    def _default_model(provider: str) -> str:
        if provider in {"gemini", "google"}:
            return "gemini-2.5-flash"
        if provider == "anthropic":
            return "claude-3-5-sonnet-latest"
        return "gpt-4o-mini"

    async def _call_openai(self, model: str, system_prompt: str, user_prompt: str) -> AIResult:
        try:
            resp = await self.http.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.settings.ai_api_key}"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.6,
                },
                timeout=25.0,
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"].strip()
            usage = data.get("usage", {})
            return AIResult(
                output=content,
                provider="openai",
                model=model,
                prompt_tokens=int(usage.get("prompt_tokens", 0)),
                completion_tokens=int(usage.get("completion_tokens", 0)),
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"code": "ai_provider_error", "message": "AI provider request failed."},
            ) from exc

    async def _call_gemini(self, model: str, system_prompt: str, user_prompt: str) -> AIResult:
        try:
            resp = await self.http.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                params={"key": self.settings.ai_api_key},
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                },
                timeout=25.0,
            )
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates", [])
            content = candidates[0]["content"]["parts"][0]["text"].strip()
            usage = data.get("usageMetadata", {})
            return AIResult(
                output=content,
                provider="gemini",
                model=model,
                prompt_tokens=int(usage.get("promptTokenCount", 0)),
                completion_tokens=int(usage.get("candidatesTokenCount", 0)),
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"code": "ai_provider_error", "message": "AI provider request failed."},
            ) from exc

    async def _call_anthropic(self, model: str, system_prompt: str, user_prompt: str) -> AIResult:
        try:
            resp = await self.http.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.settings.ai_api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": model,
                    "max_tokens": 1200,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
                timeout=25.0,
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["content"][0]["text"].strip()
            usage = data.get("usage", {})
            return AIResult(
                output=content,
                provider="anthropic",
                model=model,
                prompt_tokens=int(usage.get("input_tokens", 0)),
                completion_tokens=int(usage.get("output_tokens", 0)),
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"code": "ai_provider_error", "message": "AI provider request failed."},
            ) from exc
