import httpx

from app.config import get_settings

SYSTEM_PROMPT = (
    "You are a professional translator working with open-source intelligence "
    "material (news posts, Telegram messages) about armed conflicts. Translate "
    "the user's message into English. Preserve the meaning, tone, names, "
    "place names, military unit designations, dates and numbers exactly. Keep "
    "the original line breaks. Do not add commentary, notes, or explanations. "
    "Output only the translation."
)


class TranslationError(Exception):
    pass


async def translate_to_english(text: str, source_lang: str | None = None) -> str:
    """Translate text to English via the configured Ollama endpoint."""
    settings = get_settings()
    if not settings.ollama_enabled:
        raise TranslationError("OLLAMA_BASE_URL is not configured")

    text = text[: settings.translate_max_chars]
    hint = f" The source language is '{source_lang}'." if source_lang else ""
    headers = {}
    if settings.ollama_api_key:
        headers["Authorization"] = f"Bearer {settings.ollama_api_key}"

    payload = {
        "model": settings.ollama_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT + hint},
            {"role": "user", "content": text},
        ],
        "stream": False,
        "options": {"temperature": 0.1},
    }
    try:
        async with httpx.AsyncClient(timeout=settings.ollama_timeout_seconds) as client:
            resp = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json=payload,
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        raise TranslationError(f"Ollama request failed: {exc}") from exc

    content = (data.get("message") or {}).get("content", "").strip()
    if not content:
        raise TranslationError(f"Ollama returned an empty translation: {data}")
    return content
