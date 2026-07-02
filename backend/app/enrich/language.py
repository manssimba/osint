import re

from langdetect import DetectorFactory, LangDetectException, detect

# langdetect is probabilistic; a fixed seed makes results deterministic
DetectorFactory.seed = 0

_URL_RE = re.compile(r"https?://\S+")
_HANDLE_RE = re.compile(r"[@#]\w+")


def detect_language(text: str) -> str | None:
    """Best-effort ISO 639-1 language code, or None if undetectable.

    URLs and @handles/#tags are stripped first — Telegram posts are full of
    them and they skew detection toward English.
    """
    cleaned = _HANDLE_RE.sub(" ", _URL_RE.sub(" ", text)).strip()
    if len(cleaned) < 3:
        return None
    try:
        return detect(cleaned)
    except LangDetectException:
        return None


def initial_translation_status(lang: str | None) -> str:
    """English content needs no translation; everything else is queued."""
    return "skipped" if lang == "en" else "pending"
