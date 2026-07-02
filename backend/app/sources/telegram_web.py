import re
from datetime import datetime

import httpx
from selectolax.parser import HTMLParser, Node

from app.models import Source
from app.sources.base import USER_AGENT, RawItem, SourceError, SourcePlugin

_BG_URL_RE = re.compile(r"background-image:\s*url\('([^']+)'\)")


def _node_text(node: Node | None) -> str:
    """Extract text preserving <br> line breaks, which selectolax drops."""
    if node is None:
        return ""
    html = node.html or ""
    html = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    return HTMLParser(html).text(separator="", strip=False).strip()


def parse_channel_page(html: str, channel: str) -> list[RawItem]:
    """Parse a t.me/s/<channel> public preview page into RawItems, oldest first."""
    tree = HTMLParser(html)
    messages = tree.css("div.tgme_widget_message")
    items: list[RawItem] = []
    for msg in messages:
        data_post = msg.attributes.get("data-post")  # e.g. "channel/12345"
        if not data_post or "/" not in data_post:
            continue
        message_id = data_post.rsplit("/", 1)[-1]

        text = _node_text(msg.css_first("div.tgme_widget_message_text"))

        media: list[dict] = []
        for photo in msg.css("a.tgme_widget_message_photo_wrap"):
            match = _BG_URL_RE.search(photo.attributes.get("style") or "")
            if match:
                media.append({"type": "photo", "url": match.group(1)})
        for video in msg.css("video"):
            src = video.attributes.get("src")
            if src:
                media.append({"type": "video", "url": src})
        if msg.css_first("i.tgme_widget_message_video_thumb") and not any(
            m["type"] == "video" for m in media
        ):
            media.append({"type": "video", "url": None})

        if not text and not media:
            continue

        published_at = None
        time_node = msg.css_first("a.tgme_widget_message_date time")
        if time_node and time_node.attributes.get("datetime"):
            try:
                published_at = datetime.fromisoformat(time_node.attributes["datetime"])
            except ValueError:
                pass

        forwarded = msg.css_first("a.tgme_widget_message_forwarded_from_name")
        author = _node_text(forwarded) or None

        items.append(
            RawItem(
                external_id=message_id,
                original_text=text or "[media-only post]",
                url=f"https://t.me/{channel}/{message_id}",
                author=author,
                published_at=published_at,
                media=media,
            )
        )
    return items


class TelegramWebSource(SourcePlugin):
    """Keyless Telegram ingestion via the public t.me/s/<channel> web preview.

    Only works for public channels with the web preview enabled, and only sees
    roughly the 20 most recent posts per poll — enough for continuous polling.
    """

    type = "telegram_web"

    async def fetch_new(self, source: Source) -> list[RawItem]:
        channel = source.identifier
        async with httpx.AsyncClient(
            timeout=30, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            try:
                resp = await client.get(f"https://t.me/s/{channel}")
                resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise SourceError(f"failed to fetch t.me/s/{channel}: {exc}") from exc

        items = parse_channel_page(resp.text, channel)
        if not items:
            raise SourceError(
                f"no posts found on t.me/s/{channel} — the channel may not exist, "
                "may be private, or has its web preview disabled (try the "
                "telegram_mtproto source type instead)"
            )
        return items
