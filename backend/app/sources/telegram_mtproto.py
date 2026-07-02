import asyncio

from telethon import TelegramClient
from telethon.errors import RPCError

from app.config import get_settings
from app.models import Source
from app.sources.base import RawItem, SourceError, SourcePlugin

LOGIN_HINT = (
    "Telegram session not authorized. Run the interactive login once: "
    "docker compose run --rm worker python -m app.telegram_login"
)


class TelegramMtprotoSource(SourcePlugin):
    """Full Telegram API ingestion via Telethon (requires my.telegram.org creds).

    Tracks the last seen message id in source.meta so each poll only pulls new
    messages. Requires a one-time interactive login (see app/telegram_login.py)
    that persists a session file.
    """

    type = "telegram_mtproto"

    def __init__(self) -> None:
        self._client: TelegramClient | None = None
        self._lock = asyncio.Lock()

    async def _get_client(self) -> TelegramClient:
        async with self._lock:
            if self._client is None:
                settings = get_settings()
                self._client = TelegramClient(
                    settings.telegram_session_path,
                    int(settings.telegram_api_id),
                    settings.telegram_api_hash,
                )
            if not self._client.is_connected():
                await self._client.connect()
            if not await self._client.is_user_authorized():
                raise SourceError(LOGIN_HINT)
            return self._client

    async def fetch_new(self, source: Source) -> list[RawItem]:
        client = await self._get_client()
        last_id = int(source.meta.get("last_message_id") or 0)

        items: list[RawItem] = []
        max_id = last_id
        try:
            if last_id:
                iterator = client.iter_messages(
                    source.identifier, min_id=last_id, reverse=True, limit=200
                )
            else:
                iterator = client.iter_messages(source.identifier, limit=30)
            async for msg in iterator:
                text = (msg.message or "").strip()
                media: list[dict] = []
                if msg.photo:
                    media.append({"type": "photo", "url": None})
                if msg.video:
                    media.append({"type": "video", "url": None})
                if not text and not media:
                    continue
                items.append(
                    RawItem(
                        external_id=str(msg.id),
                        original_text=text or "[media-only post]",
                        url=f"https://t.me/{source.identifier}/{msg.id}",
                        author=getattr(msg.forward, "from_name", None) if msg.forward else None,
                        published_at=msg.date,
                        media=media,
                    )
                )
                max_id = max(max_id, msg.id)
        except RPCError as exc:
            raise SourceError(f"Telegram API error for {source.identifier}: {exc}") from exc
        except ValueError as exc:
            # Telethon raises ValueError for unknown usernames
            raise SourceError(f"cannot resolve channel {source.identifier}: {exc}") from exc

        if not last_id:
            items.reverse()  # newest-first fetch -> oldest first
        if max_id > last_id:
            source.meta = {**source.meta, "last_message_id": max_id}
        return items
